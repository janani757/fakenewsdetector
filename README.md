# Fake News Detection System

An AI/ML-powered Fake News Detection System built using Python, Flask, Natural Language Processing (NLP), and Machine Learning.

The application analyzes news articles and text to identify patterns associated with REAL and FAKE news. It also includes tools for organizing news reports and analyzing their potential impact.

## Project Overview

This project combines an NLP-based classification model with a Flask web application.

The system uses TF-IDF vectorization and machine learning algorithms to analyze news content and generate prediction results with confidence scores.

**Important:** Model predictions are indicators based on learned patterns, not proof that a news claim is true or false.

## Features

### 1. Fake News Detection
- Text-based fake news detection.
- URL-based article analysis.
- Batch news analysis.
- REAL / FAKE prediction with confidence score.
- Explainability using influential words.
- PDF report generation.
- Voice input support.

### 2. Personal News Feed Cleaner
- Add news articles using URLs, headlines, or text.
- Identify duplicate and similar news reports.
- Group related articles into story groups.
- Compare prediction labels across related reports.
- Remove articles from the feed.
- Refresh the news feed.

### 3. News Impact Analyzer
- Analyze news under Health, Education, Finance, and Public Safety categories.
- Identify potentially affected groups.
- Display positive and negative impact signals.
- Provide practical guidance based on the analysis.
- Include the existing model prediction as one analysis signal.

### 4. User Management
- User registration and login.
- Secure password hashing.
- Personal detection history.
- User dashboard.
- Admin functionality.

### 5. Analytics and Explainability
- Model performance metrics.
- Confusion matrix visualization.
- Model comparison.
- Dataset analysis.
- Word clouds.
- Explainability features.

### 6. Additional Features
- Interactive media literacy quiz.
- Dark and light themes.
- REST API endpoints.
- PDF and CSV exports.
- API rate limiting.
- Application logging.
- Health-check endpoint.

## Tech Stack

| Category | Technologies |
|---|---|
| Programming | Python |
| Backend | Flask |
| Machine Learning | Scikit-learn |
| NLP | TF-IDF, NLTK |
| Database | SQLite, SQLAlchemy |
| Frontend | HTML, CSS, JavaScript |
| Visualization | Matplotlib, Seaborn |
| PDF Reports | ReportLab |
| Deployment | Render, Gunicorn |

## Architecture

```text
                User
                  |
                  v
           Flask Web Application
                  |
          ---------------------
          |         |         |
          v         v         v
       Fake News  News Feed  Impact
       Detection  Cleaner    Analyzer
          |         |         |
          v         v         v
       NLP/ML    Similarity  Category &
       Model     Grouping    Impact Signals
          |
          v
       Prediction
          |
          v
     Results Dashboard
```

## Project Structure

```text
fake-news-detection/
│
├── app.py
├── news_modules.py
├── requirements.txt
├── Procfile
├── runtime.txt
├── .gitignore
│
├── model/
│   ├── preprocess.py
│   ├── explain.py
│   ├── train_model.py
│   └── model artifacts
│
├── templates/
│   ├── base.html
│   └── news_tools.html
│
├── static/
│   ├── css/
│   ├── js/
│   └── img/
│
├── data/
├── tests/
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```powershell
git clone https://github.com/janani757/fakenewsdetector.git
cd fakenewsdetector
```

### 2. Create a virtual environment

```powershell
python -m venv venv
```

### 3. Activate the environment

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 5. Run the application

```powershell
python app.py
```

Open the application:

```text
http://127.0.0.1:5000
```

## Application Modules

| Module | Route |
|---|---|
| Home | `/` |
| News Feed Cleaner | `/news-feed` |
| News Impact Analyzer | `/impact-analyzer` |

## Key Learning Outcomes

- Practical implementation of NLP and machine learning.
- Flask backend development.
- REST API integration.
- News similarity grouping.
- Data analysis and visualization.
- Modular application development.
- GitHub version control and deployment workflow.

## Project Contributions

The existing Fake News Detection application was extended with additional modules:

- Personal News Feed Cleaner.
- News Impact Analyzer.
- Related-news grouping and duplicate identification.
- News category and affected-group analysis.

These additions extend the existing application's functionality.

## Limitations

- Machine learning predictions do not independently verify factual claims.
- URL extraction may not work with every website.
- Model performance depends on the training dataset.
- Impact analysis signals should be treated as decision-support information, not verified real-world outcomes.





---

**Repository:** https://github.com/janani757/fakenewsdetector

**Status:** Development and deployment preparation.
