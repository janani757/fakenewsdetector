import ipaddress
import json
import re
import socket
from difflib import SequenceMatcher
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from flask import Blueprint, jsonify, render_template, request
from sqlalchemy import inspect, text as sql_text


def register_news_modules(app, db, login_required, current_user,
                          run_prediction, get_related_factchecks):

    bp = Blueprint("news_tools", __name__)

    class SavedNews(db.Model):
        __tablename__ = "saved_news"
        id = db.Column(db.Integer, primary_key=True)
        user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
        title = db.Column(db.String(500), nullable=False)
        url = db.Column(db.String(2000), default="")
        article_text = db.Column(db.Text, nullable=False)
        prediction = db.Column(db.String(20), default="UNKNOWN")
        confidence = db.Column(db.Float, default=0)
        source_domain = db.Column(db.String(255), default="")
        factchecks_json = db.Column(db.Text, nullable=False, default="[]")
        created_at = db.Column(db.DateTime, server_default=db.func.now())

    class ImpactRecord(db.Model):
        __tablename__ = "impact_records"
        id = db.Column(db.Integer, primary_key=True)
        user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
        title = db.Column(db.String(500), nullable=False)
        category = db.Column(db.String(50), nullable=False)
        polarity = db.Column(db.String(40), nullable=False)
        affected_groups = db.Column(db.Text, nullable=False)
        guidance = db.Column(db.Text, nullable=False)
        prediction = db.Column(db.String(20), default="UNKNOWN")
        confidence = db.Column(db.Float, default=0)
        created_at = db.Column(db.DateTime, server_default=db.func.now())

    with app.app_context():
        db.create_all()
        columns = {c["name"] for c in inspect(db.engine).get_columns("saved_news")}
        if "factchecks_json" not in columns:
            with db.engine.begin() as connection:
                connection.execute(sql_text(
                    "ALTER TABLE saved_news ADD COLUMN factchecks_json TEXT NOT NULL DEFAULT '[]'"
                ))

    def get_prediction(article):
        try:
            result = run_prediction(article) or {}
            label = str(result.get("prediction", "UNKNOWN")).upper()
            if label not in ("REAL", "FAKE"):
                label = "UNKNOWN"
            confidence = float(result.get("confidence", 0) or 0)
            return {
                "prediction": label,
                "confidence": max(0, min(100, confidence))
            }
        except Exception:
            app.logger.exception("Prediction failed")
            return {"prediction": "UNKNOWN", "confidence": 0}

    def get_factchecks(article):
        try:
            result = get_related_factchecks(article) or []
            output = []
            if isinstance(result, list):
                for item in result[:5]:
                    if not isinstance(item, dict):
                        continue
                    url = str(item.get("url") or "")
                    parsed = urlparse(url) if url else None
                    if url and (not parsed or parsed.scheme not in ("http", "https")):
                        url = ""
                    output.append({
                        "text": str(item.get("text") or "")[:300],
                        "rating": str(item.get("rating") or "Unrated")[:100],
                        "publisher": str(item.get("publisher") or "Unknown source")[:150],
                        "url": url[:1000]
                    })
            return output
        except Exception:
            app.logger.exception("Fact-check lookup failed")
            return []

    def fetch_article(url):
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Enter a valid HTTP or HTTPS article URL.")
        if parsed.username or parsed.password:
            raise ValueError("URLs containing credentials are not allowed.")

        host = parsed.hostname.lower().rstrip(".")
        if host == "localhost" or host.endswith(".local"):
            raise ValueError("Local URLs are not allowed.")

        try:
            addresses = socket.getaddrinfo(
                host, parsed.port or (443 if parsed.scheme == "https" else 80)
            )
            if not addresses:
                raise ValueError("Could not resolve website.")
            for address in addresses:
                if not ipaddress.ip_address(address[4][0]).is_global:
                    raise ValueError("Private network URLs are not allowed.")
        except ValueError:
            raise
        except Exception:
            raise ValueError("Could not validate website address.")

        response = requests.get(
            url,
            timeout=(5, 12),
            allow_redirects=False,
            stream=True,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        if 300 <= response.status_code < 400:
            response.close()
            raise ValueError("URL redirects. Enter the final article URL.")

        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        if content_type and "html" not in content_type and "text" not in content_type:
            response.close()
            raise ValueError("URL does not contain an HTML article.")

        body = response.raw.read(2000000, decode_content=True)
        response.close()

        soup = BeautifulSoup(body, "html.parser")
        for element in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            element.decompose()

        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        article = " ".join(p for p in paragraphs if p).strip()

        if len(article) < 50:
            raise ValueError("Could not extract enough article text. Paste it manually.")

        return title[:500] or "Untitled article", article[:20000], host

    stop_words = {
        "the", "and", "for", "with", "that", "this", "from", "have",
        "was", "were", "are", "will", "about", "their", "they", "said"
    }

    def normalize(value):
        return re.sub(r"[^a-z0-9 ]", " ", (value or "").lower())

    def similarity(a, b):
        left = {w for w in normalize(a).split() if len(w) > 2 and w not in stop_words}
        right = {w for w in normalize(b).split() if len(w) > 2 and w not in stop_words}
        if not left or not right:
            return 0
        jaccard = len(left & right) / len(left | right)
        sequence = SequenceMatcher(
            None, normalize(a)[:2500], normalize(b)[:2500]
        ).ratio()
        return max(jaccard, sequence * 0.72)

    def build_feed(user_id):
        entries = (
            SavedNews.query.filter_by(user_id=user_id)
            .order_by(SavedNews.created_at.desc())
            .limit(150).all()
        )

        groups = []

        for entry in entries:
            comparison = entry.title + " " + entry.article_text[:1500]
            best_group = None
            best_score = 0

            for group in groups:
                score = max(
                    similarity(entry.title, group["_comparison_title"]),
                    similarity(comparison, group["_comparison"])
                )
                if score > best_score:
                    best_score = score
                    best_group = group

            item = {
                "id": entry.id,
                "title": entry.title,
                "url": entry.url or "",
                "domain": entry.source_domain or "",
                "prediction": entry.prediction or "UNKNOWN",
                "confidence": round(entry.confidence or 0, 1),
                "created_at": entry.created_at.isoformat() if entry.created_at else "",
                "factchecks": json.loads(entry.factchecks_json or "[]")
            }

            if best_group and best_score >= 0.32:
                best_group["items"].append(item)
            else:
                groups.append({
                    "title": entry.title,
                    "items": [item],
                    "_comparison": comparison,
                    "_comparison_title": entry.title
                })

        for group in groups:
            labels = {x["prediction"] for x in group["items"]}
            group["possible_conflict"] = "REAL" in labels and "FAKE" in labels
            group["duplicate_count"] = len(group["items"])
            group["items"].sort(
                key=lambda x: x["created_at"], reverse=True
            )
            group["title"] = group["items"][0]["title"]
            group.pop("_comparison", None)
            group.pop("_comparison_title", None)

        return groups

    @bp.route("/news-feed")
    @login_required
    def news_feed_page():
        return render_template("news_tools.html", active="news-feed")

    @bp.route("/impact-analyzer")
    @login_required
    def impact_page():
        return render_template("news_tools.html", active="impact")

    @bp.route("/api/news-feed", methods=["GET"])
    @login_required
    def get_feed():
        groups = build_feed(current_user.id)
        items = [item for group in groups for item in group["items"]]
        return jsonify({"groups": groups, "items": items})

    @bp.route("/api/news-feed/add", methods=["POST"])
    @login_required
    def add_news():
        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        url = (data.get("url") or "").strip()
        article = (data.get("text") or data.get("article_text") or "").strip()
        domain = ""

        try:
            if url:
                fetched_title, fetched_article, domain = fetch_article(url)
                title = title or fetched_title
                article = article or fetched_article

            if not title and article:
                title = article[:100]

            if len(title) < 3 or len(article) < 20:
                return jsonify({
                    "error": "Provide a headline and article text, or a working article URL."
                }), 400

            if url and SavedNews.query.filter_by(
                user_id=current_user.id, url=url
            ).first():
                return jsonify({"error": "This URL is already in your feed."}), 409

            prediction = get_prediction(article)
            factchecks = get_factchecks(article)

            entry = SavedNews(
                user_id=current_user.id,
                title=title[:500],
                url=url[:2000],
                article_text=article[:20000],
                prediction=prediction["prediction"],
                confidence=prediction["confidence"],
                source_domain=domain,
                factchecks_json=json.dumps(factchecks, ensure_ascii=False)
            )

            db.session.add(entry)
            db.session.commit()

            return jsonify({
                "message": "Article added.",
                "id": entry.id,
                "prediction": entry.prediction,
                "confidence": entry.confidence,
                "factchecks": factchecks
            }), 201

        except ValueError as error:
            db.session.rollback()
            return jsonify({"error": str(error)}), 400
        except requests.RequestException:
            db.session.rollback()
            return jsonify({"error": "Could not retrieve the article URL."}), 400
        except Exception:
            db.session.rollback()
            app.logger.exception("News feed add failed")
            return jsonify({"error": "Could not add article. Check server logs."}), 500

    @bp.route("/api/news-feed/<int:item_id>", methods=["DELETE"])
    @login_required
    def delete_news(item_id):
        entry = SavedNews.query.filter_by(
            id=item_id, user_id=current_user.id
        ).first()

        if not entry:
            return jsonify({"error": "Article not found."}), 404

        db.session.delete(entry)
        db.session.commit()
        return jsonify({"message": "Article removed."})

    def count_terms(value, terms):
        value = normalize(value)
        total = 0
        for term in terms:
            term = normalize(term)
            if term:
                total += len(re.findall(
                    r"(?<!\w)" + re.escape(term) + r"(?!\w)", value
                ))
        return total

    @bp.route("/api/impact/analyze", methods=["POST"])
    @login_required
    def analyze_impact():
        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        article = (data.get("text") or data.get("article_text") or "").strip()

        if len(article) < 20:
            return jsonify({"error": "Enter at least 20 characters of news text."}), 400

        combined = title + " " + article

        categories = {
            "Health": [
                "health", "hospital", "disease", "medicine", "doctor",
                "virus", "patient", "medical", "vaccine", "treatment"
            ],
            "Education": [
                "school", "college", "student", "exam", "education",
                "university", "teacher", "scholarship", "classroom"
            ],
            "Finance": [
                "bank", "money", "loan", "tax", "market", "stock",
                "price", "inflation", "economy", "investment", "salary"
            ],
            "Public Safety": [
                "police", "crime", "accident", "fire", "safety",
                "emergency", "disaster", "violence", "rescue", "flood"
            ]
        }

        affected = {
            "Health": [
                "Patients", "Healthcare workers", "Families and caregivers",
                "Public health services"
            ],
            "Education": [
                "Students", "Teachers", "Parents", "Educational institutions"
            ],
            "Finance": [
                "Consumers", "Investors", "Small businesses", "Households"
            ],
            "Public Safety": [
                "Residents", "Commuters", "Emergency services", "Local communities"
            ],
            "General": ["General public", "Relevant local communities"]
        }

        scores = {
            name: count_terms(combined, words)
            for name, words in categories.items()
        }
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        category = ranked[0][0] if ranked and ranked[0][1] else "General"

        secondary = [
            name for name, score in ranked[1:]
            if score > 0 and score >= max(1, ranked[0][1] * 0.65)
        ] if category != "General" else []

        positive_words = [
            "improve", "improved", "benefit", "success", "growth",
            "support", "recovery", "protect", "save", "expand"
        ]
        negative_words = [
            "death", "injury", "crisis", "outbreak", "fraud",
            "loss", "damage", "shortage", "risk", "attack", "decline"
        ]

        positive = count_terms(combined, positive_words)
        negative = count_terms(combined, negative_words)

        if positive > negative:
            polarity = "Potentially positive"
        elif negative > positive:
            polarity = "Potentially negative"
        else:
            polarity = "Mixed or unclear"

        guidance = {
            "Health": "Check official health department or hospital guidance. Do not change medication or treatment based on one news report.",
            "Education": "Confirm exam dates, admissions and policy changes with the official school, university or education department.",
            "Finance": "Verify financial claims with the relevant regulator, bank or company. Avoid financial decisions based on one report.",
            "Public Safety": "Follow verified emergency instructions from local authorities. Do not forward unconfirmed alerts.",
            "General": "Check the original source, publication date and independent reliable coverage before sharing or acting."
        }[category]

        prediction = get_prediction(article)
        factchecks = get_factchecks(title + ". " + article)

        try:
            record = ImpactRecord(
                user_id=current_user.id,
                title=(title or article[:100])[:500],
                category=category,
                polarity=polarity,
                affected_groups=", ".join(affected[category]),
                guidance=guidance,
                prediction=prediction["prediction"],
                confidence=prediction["confidence"]
            )
            db.session.add(record)
            db.session.commit()
        except Exception:
            db.session.rollback()
            app.logger.exception("Impact record save failed")
            return jsonify({"error": "Analysis could not be saved."}), 500

        return jsonify({
            "category": category,
            "secondary_categories": secondary,
            "category_scores": scores,
            "affected_groups": affected[category],
            "potential_impact": polarity,
            "signals": {"positive": positive, "negative": negative},
            "guidance": guidance,
            "model_prediction": prediction["prediction"],
            "model_confidence": prediction["confidence"],
            "factchecks": factchecks,
            "note": "Impact labels are keyword-based estimates, not verified predictions. REAL/FAKE is a model classification signal, not proof of truth."
        })

    app.register_blueprint(bp)
