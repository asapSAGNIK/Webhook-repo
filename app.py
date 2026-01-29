"""
GitHub Webhook Receiver - Flask Application

This application receives GitHub webhook events (Push, Pull Request, Merge),
stores them in MongoDB, and provides an API for the frontend to poll.

Author: Developer Assessment
Date: January 2026
"""

import os
from datetime import datetime
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from pymongo import MongoClient, DESCENDING
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# =============================================================================
# Flask Application Configuration
# =============================================================================

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Configuration from environment variables
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'default-secret-key')
DEBUG = os.getenv('DEBUG', 'True').lower() == 'true'

# =============================================================================
# MongoDB Configuration
# =============================================================================

MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('DB_NAME', 'github_webhooks')
COLLECTION_NAME = os.getenv('COLLECTION_NAME', 'events')

# Initialize MongoDB client
mongo_client = MongoClient(MONGO_URI)
db = mongo_client[DB_NAME]
events_collection = db[COLLECTION_NAME]


# =============================================================================
# Helper Functions
# =============================================================================

def format_timestamp(timestamp_str: str) -> str:
    """
    Convert ISO 8601 timestamp to the required display format.
    
    Args:
        timestamp_str: ISO 8601 formatted timestamp string
        
    Returns:
        Formatted string like "1st April 2021 - 9:30 PM UTC"
    """
    try:
        # Handle different timestamp formats from GitHub
        if timestamp_str:
            # Remove 'Z' suffix and parse
            if timestamp_str.endswith('Z'):
                timestamp_str = timestamp_str[:-1]
            
            # Parse the timestamp
            dt = datetime.fromisoformat(timestamp_str.replace('Z', ''))
            
            # Get day with ordinal suffix
            day = dt.day
            if 10 <= day % 100 <= 20:
                suffix = 'th'
            else:
                suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(day % 10, 'th')
            
            # Format the timestamp
            formatted = dt.strftime(f"{day}{suffix} %B %Y - %I:%M %p UTC")
            return formatted
    except Exception as e:
        print(f"Error formatting timestamp: {e}")
    
    return timestamp_str


def get_current_utc_timestamp() -> str:
    """
    Get the current UTC timestamp in ISO 8601 format.
    
    Returns:
        Current UTC timestamp as string
    """
    from datetime import timezone
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def parse_push_event(payload: dict) -> dict:
    """
    Parse a GitHub push event and extract relevant data.
    
    Args:
        payload: GitHub webhook payload for push event
        
    Returns:
        Dictionary with event data matching MongoDB schema
    """
    # Extract the branch name from ref (refs/heads/branch_name)
    ref = payload.get('ref', '')
    branch_name = ref.replace('refs/heads/', '') if ref else 'unknown'
    
    # Get the latest commit hash as request_id
    commits = payload.get('commits', [])
    if commits:
        request_id = commits[-1].get('id', '')[:7]  # Short hash
    else:
        request_id = payload.get('after', '')[:7]
    
    # Get author name from pusher
    pusher = payload.get('pusher', {})
    author = pusher.get('name', 'Unknown')
    
    # Get timestamp - use head_commit timestamp or current time
    head_commit = payload.get('head_commit', {})
    raw_timestamp = head_commit.get('timestamp', None)
    
    # Debug: Print what we're receiving
    print(f"Raw timestamp from GitHub: {raw_timestamp}")
    
    if raw_timestamp:
        # GitHub sends timestamps with timezone offset like "2026-01-29T15:19:00+05:30"
        # We need to convert this to UTC
        try:
            from datetime import timezone
            # Parse the timestamp with timezone info
            if '+' in raw_timestamp or raw_timestamp.endswith('Z'):
                # Has timezone info - parse and convert to UTC
                dt = datetime.fromisoformat(raw_timestamp.replace('Z', '+00:00'))
                # Convert to UTC
                dt_utc = dt.astimezone(timezone.utc)
                timestamp = dt_utc.strftime('%Y-%m-%dT%H:%M:%SZ')
            else:
                # No timezone info - assume it's already UTC
                timestamp = raw_timestamp
            print(f"Converted to UTC: {timestamp}")
        except Exception as e:
            print(f"Error parsing timestamp: {e}")
            timestamp = get_current_utc_timestamp()
    else:
        timestamp = get_current_utc_timestamp()
    
    return {
        'request_id': request_id,
        'author': author,
        'action': 'PUSH',
        'from_branch': None,  # Push doesn't have a source branch
        'to_branch': branch_name,
        'timestamp': timestamp
    }


def parse_pull_request_event(payload: dict) -> dict:
    """
    Parse a GitHub pull request event and extract relevant data.
    
    Args:
        payload: GitHub webhook payload for pull request event
        
    Returns:
        Dictionary with event data matching MongoDB schema,
        or None if not a relevant action
    """
    action = payload.get('action', '')
    pull_request = payload.get('pull_request', {})
    
    # Determine if this is a merge or a new PR
    if action == 'closed' and pull_request.get('merged', False):
        # This is a MERGE event
        event_action = 'MERGE'
        # The merger is the user who merged the PR
        merged_by = pull_request.get('merged_by', {})
        author = merged_by.get('login', 'Unknown')
        timestamp = pull_request.get('merged_at', get_current_utc_timestamp())
    elif action == 'opened':
        # This is a new PULL_REQUEST event
        event_action = 'PULL_REQUEST'
        user = pull_request.get('user', {})
        author = user.get('login', 'Unknown')
        timestamp = pull_request.get('created_at', get_current_utc_timestamp())
    else:
        # Ignore other PR actions (edited, closed without merge, etc.)
        return None
    
    # Get branch information
    head = pull_request.get('head', {})
    base = pull_request.get('base', {})
    from_branch = head.get('ref', 'unknown')
    to_branch = base.get('ref', 'unknown')
    
    # Use PR number as request_id
    request_id = str(pull_request.get('number', ''))
    
    return {
        'request_id': request_id,
        'author': author,
        'action': event_action,
        'from_branch': from_branch,
        'to_branch': to_branch,
        'timestamp': timestamp
    }


def save_event_to_db(event_data: dict) -> bool:
    """
    Save an event to MongoDB, avoiding duplicates.
    
    Args:
        event_data: Dictionary with event data
        
    Returns:
        True if saved successfully, False otherwise
    """
    try:
        # Check for duplicate based on request_id and action
        existing = events_collection.find_one({
            'request_id': event_data['request_id'],
            'action': event_data['action']
        })
        
        if existing:
            print(f"Duplicate event detected: {event_data['request_id']}")
            return False
        
        # Insert the event
        result = events_collection.insert_one(event_data)
        print(f"Event saved with ID: {result.inserted_id}")
        return True
        
    except Exception as e:
        print(f"Error saving event to database: {e}")
        return False


# =============================================================================
# Routes
# =============================================================================

@app.route('/')
def index():
    """
    Serve the main UI page.
    
    Returns:
        Rendered HTML template
    """
    return render_template('index.html')


@app.route('/webhook', methods=['POST'])
def webhook():
    """
    Receive and process GitHub webhook events.
    
    Handles:
        - push events
        - pull_request events (opened, merged)
    
    Returns:
        JSON response with status
    """
    # Get the event type from headers
    event_type = request.headers.get('X-GitHub-Event', '')
    
    # Get the payload
    payload = request.json
    
    if not payload:
        return jsonify({'status': 'error', 'message': 'No payload received'}), 400
    
    print(f"Received {event_type} event")
    
    event_data = None
    
    # Parse based on event type
    if event_type == 'push':
        event_data = parse_push_event(payload)
        
    elif event_type == 'pull_request':
        event_data = parse_pull_request_event(payload)
        
    else:
        return jsonify({
            'status': 'ignored',
            'message': f'Event type {event_type} not handled'
        }), 200
    
    # Save to database if we have valid event data
    if event_data:
        saved = save_event_to_db(event_data)
        
        if saved:
            return jsonify({
                'status': 'success',
                'message': 'Event saved successfully',
                'data': {
                    'request_id': event_data['request_id'],
                    'action': event_data['action']
                }
            }), 201
        else:
            return jsonify({
                'status': 'duplicate',
                'message': 'Event already exists'
            }), 200
    
    return jsonify({
        'status': 'ignored',
        'message': 'Event not relevant'
    }), 200


@app.route('/api/events', methods=['GET'])
def get_events():
    """
    Get the latest events for the UI to display.
    
    Query Parameters:
        - last_id: The last displayed event's request_id (for pagination)
        - limit: Number of events to return (default: 20)
    
    Returns:
        JSON array of events
    """
    try:
        # Get query parameters
        last_id = request.args.get('last_id', None)
        limit = int(request.args.get('limit', 20))
        
        # Build query
        query = {}
        
        # Get events sorted by timestamp (newest first)
        events = list(
            events_collection.find(query)
            .sort('timestamp', DESCENDING)
            .limit(limit)
        )
        
        # Format events for response
        formatted_events = []
        for event in events:
            formatted_event = {
                'request_id': event.get('request_id', ''),
                'author': event.get('author', ''),
                'action': event.get('action', ''),
                'from_branch': event.get('from_branch'),
                'to_branch': event.get('to_branch', ''),
                'timestamp': event.get('timestamp', ''),
                'formatted_timestamp': format_timestamp(event.get('timestamp', ''))
            }
            formatted_events.append(formatted_event)
        
        return jsonify({
            'status': 'success',
            'count': len(formatted_events),
            'events': formatted_events
        }), 200
        
    except Exception as e:
        print(f"Error fetching events: {e}")
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/health', methods=['GET'])
def health_check():
    """
    Health check endpoint to verify the server is running.
    
    Returns:
        JSON with server status
    """
    try:
        # Check MongoDB connection
        mongo_client.admin.command('ping')
        db_status = 'connected'
    except Exception:
        db_status = 'disconnected'
    
    return jsonify({
        'status': 'healthy',
        'database': db_status,
        'timestamp': get_current_utc_timestamp()
    }), 200


# =============================================================================
# Main Entry Point
# =============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("GitHub Webhook Receiver")
    print("=" * 60)
    print(f"MongoDB URI: {MONGO_URI}")
    print(f"Database: {DB_NAME}")
    print(f"Collection: {COLLECTION_NAME}")
    print("=" * 60)
    
    # Get host and port from environment
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', 5000))
    
    # Run the Flask application
    app.run(host=host, port=port, debug=DEBUG)
