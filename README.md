# GitHub Webhook Receiver

A Flask-based webhook receiver that captures GitHub repository events (Push, Pull Request, Merge), stores them in MongoDB, and displays them in a real-time polling UI.

---

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [GitHub Webhook Setup](#github-webhook-setup)
- [API Documentation](#api-documentation)
- [Project Structure](#project-structure)

---

## 🎯 Overview

This project is part of a Developer Assessment Task. It consists of two repositories:

1. **action-repo** - A dummy GitHub repository configured with webhooks to trigger events
2. **webhook-repo** (this repository) - Flask backend + UI to receive, store, and display events

### What it does:

- Receives GitHub webhook events for Push, Pull Request, and Merge actions
- Stores events in MongoDB with a defined schema
- Displays events in real-time with 15-second polling
- Formats events according to specific requirements

---

## ✨ Features

- **Real-time Event Tracking**: Automatically polls for new events every 15 seconds
- **Multiple Event Types**: Supports PUSH, PULL_REQUEST, and MERGE events
- **Clean UI**: Modern, minimal interface with responsive design
- **Duplicate Prevention**: Frontend tracks displayed events to avoid re-displaying
- **Proper Timestamp Formatting**: Displays dates in the format "1st April 2021 - 9:30 PM UTC"

---

## 🏗 Architecture

```
┌─────────────────┐        ┌──────────────────┐        ┌─────────────┐
│                 │        │                  │        │             │
│  action-repo    │───────▶│  webhook-repo    │───────▶│   MongoDB   │
│  (GitHub Repo)  │ webhook│  (Flask Server)  │ store  │  (Database) │
│                 │        │                  │        │             │
└─────────────────┘        └──────────────────┘        └─────────────┘
                                    │
                                    │ poll every 15s
                                    ▼
                           ┌──────────────────┐
                           │                  │
                           │       UI         │
                           │   (Frontend)     │
                           │                  │
                           └──────────────────┘
```

---

## 📦 Prerequisites

- **Python 3.8+**
- **MongoDB** (local installation or MongoDB Atlas)
- **pip** (Python package manager)
- **ngrok** or similar (for exposing local server to GitHub webhooks)

---

## 🚀 Installation

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/webhook-repo.git
cd webhook-repo
```

### 2. Create Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Set Up Environment Variables

```bash
# Copy the example file
cp .env.example .env

# Edit .env with your configuration
# (see Configuration section below)
```

---

## ⚙️ Configuration

Edit the `.env` file with your settings:

```env
# MongoDB Configuration
MONGO_URI=mongodb://localhost:27017/
DB_NAME=github_webhooks
COLLECTION_NAME=events

# Flask Configuration
SECRET_KEY=your-secret-key-here
DEBUG=True
HOST=0.0.0.0
PORT=5000
```

### MongoDB Atlas Configuration

If using MongoDB Atlas:

```env
MONGO_URI=mongodb+srv://username:password@cluster.mongodb.net/?retryWrites=true&w=majority
```

---

## ▶️ Running the Application

### Start the Flask Server

```bash
python app.py
```

The server will start at `http://localhost:5000`

### Expose to Internet (for GitHub Webhooks)

Using ngrok:

```bash
ngrok http 5000
```

Note the HTTPS URL provided (e.g., `https://abc123.ngrok.io`) - you'll need this for GitHub webhook configuration.

---

## 🔗 GitHub Webhook Setup

### 1. Create action-repo on GitHub

- Create a new repository named `action-repo` on GitHub
- Initialize with a README

### 2. Configure Webhook

1. Go to your `action-repo` repository on GitHub
2. Navigate to **Settings** → **Webhooks** → **Add webhook**
3. Configure:
   - **Payload URL**: `https://your-ngrok-url.ngrok.io/webhook`
   - **Content type**: `application/json`
   - **Which events to trigger**:
     - Select "Let me select individual events"
     - Check: **Pushes**, **Pull requests**
   - Click **Add webhook**

### 3. Test the Webhook

- Push a commit to `action-repo`
- Create a pull request
- Merge a pull request
- Check the UI to see events appear

---

## 📚 API Documentation

### Endpoints

#### `POST /webhook`

Receives GitHub webhook events.

**Headers:**
- `X-GitHub-Event`: Event type (push, pull_request)

**Response:**
```json
{
    "status": "success",
    "message": "Event saved successfully",
    "data": {
        "request_id": "abc1234",
        "action": "PUSH"
    }
}
```

---

#### `GET /api/events`

Returns the latest events for the UI.

**Query Parameters:**
- `limit` (optional): Number of events to return (default: 20)

**Response:**
```json
{
    "status": "success",
    "count": 5,
    "events": [
        {
            "request_id": "abc1234",
            "author": "johndoe",
            "action": "PUSH",
            "from_branch": null,
            "to_branch": "main",
            "timestamp": "2021-04-01T21:30:00Z",
            "formatted_timestamp": "1st April 2021 - 9:30 PM UTC"
        }
    ]
}
```

---

#### `GET /api/health`

Health check endpoint.

**Response:**
```json
{
    "status": "healthy",
    "database": "connected",
    "timestamp": "2021-04-01T21:30:00Z"
}
```

---

#### `GET /`

Serves the main UI page.

---

## 📁 Project Structure

```
webhook-repo/
├── app.py                 # Main Flask application
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables (create from .env.example)
├── .env.example           # Environment variables template
├── README.md              # This file
├── templates/
│   └── index.html         # Frontend HTML template
└── static/
    ├── css/
    │   └── style.css      # Stylesheet
    └── js/
        └── app.js         # Frontend JavaScript (polling logic)
```

---

## 📊 MongoDB Schema

| Field | Type | Description |
|-------|------|-------------|
| `_id` | ObjectID | MongoDB default ID |
| `request_id` | String | Git commit hash or PR ID |
| `author` | String | GitHub username |
| `action` | String | PUSH, PULL_REQUEST, or MERGE |
| `from_branch` | String | Source branch (null for PUSH) |
| `to_branch` | String | Target branch |
| `timestamp` | String | UTC datetime string |

---

## 📝 Event Display Formats

| Action | Format |
|--------|--------|
| PUSH | `{author} pushed to {to_branch} on {timestamp}` |
| PULL_REQUEST | `{author} submitted a pull request from {from_branch} to {to_branch} on {timestamp}` |
| MERGE | `{author} merged branch {from_branch} to {to_branch} on {timestamp}` |

---

## 🛠 Development

### Running in Debug Mode

```bash
DEBUG=True python app.py
```

### Testing Webhook Locally

You can use `curl` to simulate webhook events:

```bash
# Simulate a push event
curl -X POST http://localhost:5000/webhook \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: push" \
  -d '{
    "ref": "refs/heads/main",
    "pusher": {"name": "testuser"},
    "commits": [{"id": "abc1234567890"}],
    "head_commit": {"timestamp": "2021-04-01T21:30:00Z"}
  }'
```

---

## 📄 License

This project is part of a Developer Assessment Task.

---

## 👤 Author

Developer Assessment - January 2026
