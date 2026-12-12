import re
import ipaddress
import socket
from collections import defaultdict
from difflib import SequenceMatcher
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from flask import Blueprint, render_template, request, jsonify


def register_news_modules(app, db, login_required, current_user,
                          run_prediction, get_related_factchecks):

    bp = Blueprint("news_tools", __name__)

    class SavedNews(db.Model):
        __tablename__ = "saved_news"

        id = db.Column(db.Integer, primary_key=True)
        user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
        title = db.Column(db.String(500), nullable=False)
        url = db.Column(db.String(2000), default="")
        article_text = db.Column(db.Text, nullable=False)
        prediction = db.Column(db.String(10), default="UNKNOWN")
        confidence = db.Column(db.Float, default=0)
        source_domain = db.Column(db.String(255), default="")
        created_at = db.Column(db.DateTime, server_default=db.func.now())

    class ImpactRecord(db.Model):
        __tablename__ = "impact_records"

        id = db.Column(db.Integer, primary_key=True)
        user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
        title = db.Column(db.String(500), nullable=False)
        category = db.Column(db.String(50), nullable=False)
        polarity = db.Column(db.String(30), nullable=False)
        affected_groups = db.Column(db.Text, nullable=False)
        guidance = db.Column(db.Text, nullable=False)
        prediction = db.Column(db.String(10), default="UNKNOWN")
        confidence = db.Column(db.Float, default=0)
        created_at = db.Column(db.DateTime, server_default=db.func.now())

    with app.app_context():
        db.create_all()

    def fetch_article(url):
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Enter a valid HTTP or HTTPS URL.")

        host = parsed.hostname.lower()
        if host in ("localhost",) or host.endswith(".local"):
            raise ValueError("Local URLs are not allowed.")

        try:
            addresses = socket.getaddrinfo(host, None)
            for address in addresses:
                ip = ipaddress.ip_address(address[4][0])
                if not ip.is_global:
                    raise ValueError("Private or local network URLs are not allowed.")
        except ValueError:
            raise
        except Exception:
            raise ValueError("Could not validate the website address.")

        response = requests.get(
            url,
            timeout=8,
            headers={"User-Agent": "Mozilla/5.0"},
            allow_redirects=False
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        for element in soup(["script", "style", "nav", "footer", "header"]):
            element.decompose()

        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        content = " ".join(paragraphs).strip()

        if len(content) < 50:
            raise ValueError("Not enough article text found at this URL.")

        return title[:500] or "Untitled article", content[:20000], host

    def normalize(text):
        return re.sub(r"[^a-z0-9 ]", " ", text.lower()).strip()

    def similarity(a, b):
        a_words = set(normalize(a).split())
        b_words = set(normalize(b).split())
        if not a_words or not b_words:
            return 0
        overlap = len(a_words & b_words) / len(a_words | b_words)
        sequence = SequenceMatcher(None, normalize(a), normalize(b)).ratio()
        return max(overlap, sequence * 0.75)

    def build_feed(user_id):
        entries = (SavedNews.query.filter_by(user_id=user_id)
                   .order_by(SavedNews.created_at.desc()).limit(100).all())

        groups = []
        for entry in entries:
            matched = None
            for group in groups:
                if similarity(entry.title, group["items"][0]["title"]) >= 0.38:
                    matched = group
                    break

            item = {
                "id": entry.id,
                "title": entry.title,
                "url": entry.url,
                "domain": entry.source_domain,
                "prediction": entry.prediction,
                "confidence": round(entry.confidence or 0, 1),
                "created_at": entry.created_at.isoformat() if entry.created_at else ""
            }

            if matched:
                matched["items"].append(item)
            else:
                groups.append({"items": [item]})

        for group in groups:
            labels = {item["prediction"] for item in group["items"]}
            group["possible_conflict"] = "REAL" in labels and "FAKE" in labels
            group["duplicate_count"] = len(group["items"])

        return groups

    @bp.route("/news-feed")
    @login_required
    def feed_page():
        return render_template("news_tools.html", active="news-feed")

    @bp.route("/impact-analyzer")
    @login_required
    def impact_page():
        return render_template("news_tools.html", active="impact")

    @bp.route("/api/news-feed", methods=["GET"])
    @login_required
    def get_feed():
        return jsonify({"groups": build_feed(current_user.id)})

    @bp.route("/api/news-feed/add", methods=["POST"])
    @login_required
    def add_feed_item():
        data = request.get_json(silent=True) or {}
        url = (data.get("url") or "").strip()
        title = (data.get("title") or "").strip()
        text = (data.get("text") or "").strip()
        domain = ""

        try:
            if url:
                fetched_title, fetched_text, domain = fetch_article(url)
                title = title or fetched_title
                text = text or fetched_text

            if not title and text:
                title = text[:100]

            if len(title) < 3 or len(text) < 20:
                return jsonify({"error": "Provide a headline and article text, or a working article URL."}), 400

            # Avoid saving the same article twice for this account.
            existing = SavedNews.query.filter_by(
                user_id=current_user.id, url=url
            ).first() if url else None

            if existing:
                return jsonify({"error": "This URL is already in your feed."}), 409

            result = run_prediction(text)
            entry = SavedNews(
                user_id=current_user.id,
                title=title[:500],
                url=url[:2000],
                article_text=text[:20000],
                prediction=result["prediction"],
                confidence=result["confidence"],
                source_domain=domain
            )
            db.session.add(entry)
            db.session.commit()

            return jsonify({
                "message": "Article added to your feed.",
                "id": entry.id,
                "prediction": entry.prediction,
                "confidence": entry.confidence,
                "factchecks": get_related_factchecks(text)
            }), 201

        except ValueError as error:
            return jsonify({"error": str(error)}), 400
        except requests.RequestException:
            return jsonify({"error": "Unable to retrieve that article URL."}), 400
        except Exception:
            db.session.rollback()
            app.logger.exception("News feed add failed")
            return jsonify({"error": "Could not add this article."}), 500

    @bp.route("/api/news-feed/<int:item_id>", methods=["DELETE"])
    @login_required
    def delete_feed_item(item_id):
        entry = SavedNews.query.filter_by(
            id=item_id, user_id=current_user.id
        ).first()

        if not entry:
            return jsonify({"error": "Article not found."}), 404

        db.session.delete(entry)
        db.session.commit()
        return jsonify({"message": "Article removed."})

    @bp.route("/api/impact/analyze", methods=["POST"])
    @login_required
    def analyze_impact():
        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        text = (data.get("text") or "").strip()

        if len(text) < 20:
            return jsonify({"error": "Enter at least 20 characters of news text."}), 400

        combined = (title + " " + text).lower()

        categories = {
            "Health": ["health", "hospital", "disease", "medicine", "doctor", "virus", "patient", "medical"],
            "Education": ["school", "college", "student", "exam", "education", "university", "teacher"],
            "Finance": ["bank", "money", "loan", "tax", "market", "stock", "price", "inflation", "economy"],
            "Public Safety": ["police", "crime", "accident", "fire", "safety", "emergency", "disaster", "violence"]
        }

        affected = {
            "Health": ["Patients", "Healthcare workers", "Families", "Public health services"],
            "Education": ["Students", "Teachers", "Parents", "Educational institutions"],
            "Finance": ["Consumers", "Investors", "Businesses", "Households"],
            "Public Safety": ["Residents", "Commuters", "Emergency services", "Local communities"]
        }

        positive_words = ["improve", "increase access", "benefit", "success", "growth", "support", "recovery", "protect"]
        negative_words = ["death", "injury", "crisis", "outbreak", "fraud", "loss", "damage", "shortage", "risk", "attack"]

        category_scores = {
            category: sum(combined.count(word) for word in words)
            for category, words in categories.items()
        }
        category = max(category_scores, key=category_scores.get)

        if category_scores[category] == 0:
            category = "General"

        positive = sum(combined.count(word) for word in positive_words)
        negative = sum(combined.count(word) for word in negative_words)

        if positive > negative:
            polarity = "Potentially positive"
        elif negative > positive:
            polarity = "Potentially negative"
        else:
            polarity = "Mixed or unclear"

        groups = affected.get(category, ["General public", "Relevant local communities"])

        guidance_map = {
            "Health": "Check public health authority guidance and consult qualified healthcare professionals before making medical decisions.",
            "Education": "Confirm announcements with the relevant school, college, or education department before acting.",
            "Finance": "Verify financial claims with official regulators or your bank. Do not make financial decisions from one report.",
            "Public Safety": "Follow official emergency and local authority instructions. Avoid sharing unverified alerts.",
            "General": "Compare multiple reliable reports and check the original source before sharing or acting."
        }

        prediction = run_prediction(text)
        guidance = guidance_map[category]

        record = ImpactRecord(
            user_id=current_user.id,
            title=(title or text[:100])[:500],
            category=category,
            polarity=polarity,
            affected_groups=", ".join(groups),
            guidance=guidance,
            prediction=prediction["prediction"],
            confidence=prediction["confidence"]
        )
        db.session.add(record)
        db.session.commit()

        return jsonify({
            "category": category,
            "category_scores": category_scores,
            "affected_groups": groups,
            "potential_impact": polarity,
            "guidance": guidance,
            "model_prediction": prediction["prediction"],
            "model_confidence": prediction["confidence"],
            "factchecks": get_related_factchecks(text),
            "note": "Impact labels are keyword-based estimates, not verified predictions of real-world outcomes."
        })

    app.register_blueprint(bp)
