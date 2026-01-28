/**
 * GitHub Activity Monitor - Frontend JavaScript
 * 
 * Handles polling for new events every 15 seconds,
 * formatting event messages, and preventing duplicate displays.
 * 
 * Author: Developer Assessment
 */

// =============================================================================
// Configuration
// =============================================================================

const CONFIG = {
    // Polling interval in milliseconds (15 seconds)
    POLLING_INTERVAL: 15000,

    // API endpoints
    API_EVENTS: '/api/events',
    API_HEALTH: '/api/health',

    // Maximum events to display
    MAX_EVENTS: 50
};


// =============================================================================
// State Management
// =============================================================================

/**
 * Application state object
 * Tracks displayed events to prevent duplicates
 */
const state = {
    // Set of displayed event identifiers (request_id + action)
    displayedEvents: new Set(),

    // All events currently shown
    events: [],

    // Connection status
    isConnected: false,

    // Last update timestamp
    lastUpdated: null,

    // Polling interval ID
    pollingIntervalId: null
};


// =============================================================================
// DOM Elements
// =============================================================================

const elements = {
    eventsContainer: document.getElementById('eventsContainer'),
    loadingIndicator: document.getElementById('loadingIndicator'),
    emptyState: document.getElementById('emptyState'),
    statusIndicator: document.getElementById('statusIndicator'),
    lastUpdated: document.getElementById('lastUpdated'),
    pollingStatus: document.getElementById('pollingStatus')
};


// =============================================================================
// Utility Functions
// =============================================================================

/**
 * Generate a unique key for an event to track duplicates
 * 
 * @param {Object} event - Event object
 * @returns {string} Unique event key
 */
function getEventKey(event) {
    return `${event.request_id}_${event.action}`;
}


/**
 * Format the current time for display
 * 
 * @returns {string} Formatted time string
 */
function formatCurrentTime() {
    const now = new Date();
    return now.toLocaleTimeString('en-US', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
}


/**
 * Update the connection status indicator
 * 
 * @param {string} status - Status: 'connected', 'error', or 'connecting'
 * @param {string} message - Status message to display
 */
function updateStatus(status, message) {
    const statusIndicator = elements.statusIndicator;
    const statusText = statusIndicator.querySelector('.status-text');

    // Remove existing status classes
    statusIndicator.classList.remove('connected', 'error');

    // Add new status class
    if (status === 'connected') {
        statusIndicator.classList.add('connected');
    } else if (status === 'error') {
        statusIndicator.classList.add('error');
    }

    // Update status text
    statusText.textContent = message;
    state.isConnected = (status === 'connected');
}


// =============================================================================
// Event Formatting Functions
// =============================================================================

/**
 * Format an event into a display message based on action type
 * 
 * Required formats:
 * - PUSH: "{author} pushed to {to_branch} on {timestamp}"
 * - PULL_REQUEST: "{author} submitted a pull request from {from_branch} to {to_branch} on {timestamp}"
 * - MERGE: "{author} merged branch {from_branch} to {to_branch} on {timestamp}"
 * 
 * @param {Object} event - Event object from API
 * @returns {string} HTML formatted message
 */
function formatEventMessage(event) {
    const author = `<span class="author">${escapeHtml(event.author)}</span>`;
    const fromBranch = event.from_branch
        ? `<span class="branch">${escapeHtml(event.from_branch)}</span>`
        : '';
    const toBranch = `<span class="branch">${escapeHtml(event.to_branch)}</span>`;
    const timestamp = event.formatted_timestamp || event.timestamp;

    switch (event.action) {
        case 'PUSH':
            return `${author} pushed to ${toBranch} on ${timestamp}`;

        case 'PULL_REQUEST':
            return `${author} submitted a pull request from ${fromBranch} to ${toBranch} on ${timestamp}`;

        case 'MERGE':
            return `${author} merged branch ${fromBranch} to ${toBranch} on ${timestamp}`;

        default:
            return `${author} performed ${event.action} on ${timestamp}`;
    }
}


/**
 * Escape HTML special characters to prevent XSS
 * 
 * @param {string} text - Text to escape
 * @returns {string} Escaped text
 */
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}


// =============================================================================
// UI Rendering Functions
// =============================================================================

/**
 * Create an event card HTML element
 * 
 * @param {Object} event - Event object
 * @param {boolean} isNew - Whether this is a newly added event
 * @returns {HTMLElement} Event card element
 */
function createEventCard(event, isNew = false) {
    const card = document.createElement('div');
    card.className = `event-card ${isNew ? 'new' : ''}`;
    card.dataset.eventKey = getEventKey(event);

    // Determine badge class based on action
    const badgeClass = event.action.toLowerCase().replace('_', '_');

    card.innerHTML = `
        <div class="event-header">
            <span class="event-badge ${badgeClass}">${event.action.replace('_', ' ')}</span>
            <span class="event-id">#${escapeHtml(event.request_id)}</span>
        </div>
        <div class="event-message">
            ${formatEventMessage(event)}
        </div>
        <div class="event-footer">
            <span>${event.formatted_timestamp || event.timestamp}</span>
        </div>
    `;

    return card;
}


/**
 * Render events to the container
 * 
 * @param {Array} events - Array of event objects
 * @param {boolean} isInitialLoad - Whether this is the first load
 */
function renderEvents(events, isInitialLoad = false) {
    // Hide loading indicator
    elements.loadingIndicator.style.display = 'none';

    // Check if we have events
    if (events.length === 0) {
        elements.emptyState.style.display = 'flex';
        return;
    }

    // Hide empty state
    elements.emptyState.style.display = 'none';

    // Process events and identify new ones
    const newEvents = [];
    const existingEventKeys = new Set(state.displayedEvents);

    events.forEach(event => {
        const eventKey = getEventKey(event);

        // Check if this is a new event
        if (!existingEventKeys.has(eventKey)) {
            newEvents.push(event);
            state.displayedEvents.add(eventKey);
        }
    });

    // If there are new events, add them to the beginning
    if (newEvents.length > 0 || isInitialLoad) {
        // Clear container if initial load
        if (isInitialLoad) {
            // Remove loading and empty state elements, keep them but clear event cards
            const existingCards = elements.eventsContainer.querySelectorAll('.event-card');
            existingCards.forEach(card => card.remove());

            // Add all events on initial load
            events.forEach(event => {
                const eventKey = getEventKey(event);
                state.displayedEvents.add(eventKey);
                const card = createEventCard(event, false);
                elements.eventsContainer.appendChild(card);
            });
        } else {
            // Add only new events at the beginning
            newEvents.reverse().forEach(event => {
                const card = createEventCard(event, true);

                // Insert after loading indicator and empty state
                const firstCard = elements.eventsContainer.querySelector('.event-card');
                if (firstCard) {
                    elements.eventsContainer.insertBefore(card, firstCard);
                } else {
                    elements.eventsContainer.appendChild(card);
                }
            });
        }

        // Limit the number of displayed events
        const allCards = elements.eventsContainer.querySelectorAll('.event-card');
        if (allCards.length > CONFIG.MAX_EVENTS) {
            // Remove oldest events
            for (let i = CONFIG.MAX_EVENTS; i < allCards.length; i++) {
                const cardToRemove = allCards[i];
                const eventKey = cardToRemove.dataset.eventKey;
                state.displayedEvents.delete(eventKey);
                cardToRemove.remove();
            }
        }
    }

    // Update state
    state.events = events;
}


// =============================================================================
// API Functions
// =============================================================================

/**
 * Fetch events from the API
 * 
 * @returns {Promise<Array>} Array of events
 */
async function fetchEvents() {
    try {
        const response = await fetch(CONFIG.API_EVENTS);

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();

        if (data.status === 'success') {
            return data.events || [];
        } else {
            console.error('API returned error:', data.message);
            return [];
        }
    } catch (error) {
        console.error('Error fetching events:', error);
        throw error;
    }
}


/**
 * Check API health status
 * 
 * @returns {Promise<boolean>} Whether the API is healthy
 */
async function checkHealth() {
    try {
        const response = await fetch(CONFIG.API_HEALTH);
        const data = await response.json();
        return data.status === 'healthy';
    } catch (error) {
        console.error('Health check failed:', error);
        return false;
    }
}


// =============================================================================
// Polling Logic
// =============================================================================

/**
 * Poll for new events
 * This function is called every 15 seconds
 */
async function pollEvents() {
    try {
        // Update status to show polling
        elements.pollingStatus.textContent = 'Fetching updates...';

        // Fetch events
        const events = await fetchEvents();

        // Update status
        updateStatus('connected', 'Connected');
        elements.lastUpdated.textContent = formatCurrentTime();
        elements.pollingStatus.textContent = 'Polling every 15 seconds';

        // Render events (not initial load since we've already loaded once)
        renderEvents(events, state.events.length === 0);

    } catch (error) {
        updateStatus('error', 'Connection error');
        console.error('Polling error:', error);
    }
}


/**
 * Start the polling mechanism
 */
function startPolling() {
    // Clear any existing interval
    if (state.pollingIntervalId) {
        clearInterval(state.pollingIntervalId);
    }

    // Initial poll
    pollEvents();

    // Set up polling interval (every 15 seconds)
    state.pollingIntervalId = setInterval(pollEvents, CONFIG.POLLING_INTERVAL);

    console.log(`Polling started - interval: ${CONFIG.POLLING_INTERVAL}ms`);
}


/**
 * Stop the polling mechanism
 */
function stopPolling() {
    if (state.pollingIntervalId) {
        clearInterval(state.pollingIntervalId);
        state.pollingIntervalId = null;
        console.log('Polling stopped');
    }
}


// =============================================================================
// Initialization
// =============================================================================

/**
 * Initialize the application
 */
async function init() {
    console.log('GitHub Activity Monitor - Initializing...');

    // Check API health first
    const isHealthy = await checkHealth();

    if (isHealthy) {
        updateStatus('connected', 'Connected');
    } else {
        updateStatus('error', 'Server unavailable');
    }

    // Start polling
    startPolling();

    // Handle visibility change to pause/resume polling
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
            stopPolling();
        } else {
            startPolling();
        }
    });

    console.log('Initialization complete');
}


// =============================================================================
// Application Entry Point
// =============================================================================

// Start the application when DOM is ready
document.addEventListener('DOMContentLoaded', init);
