# 📰 Fake News Detection System

An AI-powered Fake News Detection web application built using Python, Flask, and Natural Language Processing (NLP). The system analyzes news content and predicts whether it is likely to be REAL or FAKE.

## 🌐 Live Deployment

- **Live Application (Render):** https://fakenewsdetector-fals.onrender.com
- **GitHub Repository:** https://github.com/janani757/fakenewsdetector

## ✨ Features

- **News Text Detection** – Analyze news articles and headlines.
- **URL-Based Detection** – Analyze news using an article URL.
- **Batch News Analysis** – Upload CSV files and analyze multiple news articles (up to 200 rows).
- **Machine Learning Prediction** – Classify news as REAL or FAKE.
- **NLP Processing** – Process and prepare news text for prediction.
- **Responsive User Interface** – Access the application through a web browser.

## 🛠️ Technologies Used

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Backend Framework | Flask |
| Machine Learning | Scikit-learn |
| NLP | Natural Language Processing |
| Frontend | HTML, CSS, JavaScript |
| Templates | Jinja2 |
| Data Processing | Pandas, NumPy |
| Deployment | Render |
| Version Control | Git, GitHub |

## 🏗️ System Architecture

```text
       User
         |
         v
   Web Interface
         |
         v
     Flask App
         |
         v
   Text Preprocessing
         |
         v
   NLP Feature Extraction
         |
         v
 Machine Learning Model
         |
         v
  REAL / FAKE Prediction
         |
         v
    Result Display
```

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/janani757/fakenewsdetector.git
cd fakenewsdetector
```

### 2. Create a Virtual Environment

```powershell
py -3.11 -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the Application

```bash
python app.py
```

Open the application in your browser:

```text
http://127.0.0.1:5000
```

## 🎯 Project Objective

The main objective of this project is to develop an intelligent news classification application that uses machine learning and NLP techniques to identify suspicious or potentially misleading news content.

## 🔮 Future Enhancements

- Multilingual fake news detection.
- Advanced transformer-based NLP models.
- Source credibility analysis.
- Real-time fact-checking integration.
- Improved explainability and prediction insights.

## ⚠️ Disclaimer

This application is intended for educational and research purposes. Its predictions are based on learned patterns and do not independently verify the truth of a news article. Always cross-check information with reliable sources.

## 👩‍💻 Author

**Janani K**

GitHub: [janani757](https://github.com/janani757)

---

⭐ If you find this project useful, consider giving it a star!
