/**
 * Transcript Management Module
 * 
 * Handles multi-session transcript management for the call center application.
 * Supports both web chat and phone call transcripts with real-time updates.
 * 
 * Features:
 * - Multi-session support with tabs
 * - Real-time message rendering
 * - Role-based message display (user, assistant, agent, system)
 * - Typing indicators
 * - Session management (create, switch, close)
 * 
 * @module TranscriptManager
 */

// ========================================
// SESSION STORAGE AND STATE
// ========================================

/** @type {Map<string, Session>} Maps session IDs to Session objects */
const sessions = new Map();

/** @type {string|null} Currently active/visible session ID */
let activeSessionId = null;

// ========================================
// SESSION CLASS
// ========================================

/**
 * Session Class
 * Manages individual conversation session state and UI
 */
class Session {
    /**
     * Create a new session
     * @param {string} sessionId - Unique session identifier
     * @param {string} type - Session type: 'web' or 'call'
     * @param {string} callerNumber - Phone number of caller (optional, for call sessions)
     */
    constructor(sessionId, type = 'web', callerNumber = null) {
        this.sessionId = sessionId;
        this.type = type; // 'web' or 'call'
        this.callerNumber = callerNumber; // Phone number for call sessions
        this.messages = [];
        this.createdAt = new Date();
        this.isTyping = false;
    }

    /**
     * Add a message to this session
     * @param {string} role - 'user', 'assistant', 'agent', or 'system'
     * @param {string} text - Message content
     */
    addMessage(role, text) {
        console.log(`➕ Session ${this.sessionId}: Adding message [${role}]`, text.substring(0, 50) + '...');
        
        const message = {
            role,
            text,
            timestamp: new Date()
        };
        this.messages.push(message);
        
        // Update UI if this is the active session
        if (activeSessionId === this.sessionId) {
            console.log(`🖼️ Session ${this.sessionId} is active - rendering message`);
            this.renderMessage(message);
            this.scrollToBottom();
        } else {
            console.log(`⏸️ Session ${this.sessionId} is not active - message stored but not rendered`);
        }
    }

    /**
     * Render a single message in the UI
     * @param {Object} message - Message object with role, text, timestamp
     */
    renderMessage(message) {
        const panel = document.getElementById(`session-panel-${this.sessionId}`);
        if (!panel) {
            console.error(`❌ Cannot render message - panel not found: session-panel-${this.sessionId}`);
            return;
        }

        console.log(`🎨 Rendering message in panel session-panel-${this.sessionId}:`, {
            role: message.role,
            text: message.text.substring(0, 30) + '...'
        });

        // Remove typing indicator if present
        this.hideTypingIndicator();

        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${message.role}`;
        
        // Icon based on role
        const icons = {
            user: '👤',
            assistant: '🤖',
            agent: '👨‍💼',
            system: 'ℹ️'
        };

        const senderNames = {
            user: 'Customer',
            assistant: 'AI Assistant',
            agent: 'Human Agent',
            system: 'System'
        };

        const timeStr = message.timestamp.toLocaleTimeString('en-US', { 
            hour: '2-digit', 
            minute: '2-digit' 
        });

        messageDiv.innerHTML = `
            <div class="message-icon">${icons[message.role]}</div>
            <div class="message-content">
                <div class="message-meta">
                    <span class="message-sender">${senderNames[message.role]}</span>
                    <span class="message-time">${timeStr}</span>
                </div>
                <div class="message-text">${this.escapeHtml(message.text)}</div>
            </div>
        `;

        panel.appendChild(messageDiv);
        console.log(`✅ Message rendered successfully`);
    }

    /**
     * Show typing indicator for assistant or agent
     * @param {string} role - 'assistant' or 'agent'
     */
    showTypingIndicator(role = 'assistant') {
        if (this.isTyping) return;
        
        const panel = document.getElementById(`session-panel-${this.sessionId}`);
        if (!panel) return;

        this.isTyping = true;

        const icons = {
            assistant: '🤖',
            agent: '👨‍💼'
        };

        const typingDiv = document.createElement('div');
        typingDiv.className = 'typing-indicator';
        typingDiv.id = `typing-${this.sessionId}`;
        typingDiv.innerHTML = `
            <div class="message-icon">${icons[role]}</div>
            <div class="typing-dots">
                <div class="dot"></div>
                <div class="dot"></div>
                <div class="dot"></div>
            </div>
        `;

        panel.appendChild(typingDiv);
        this.scrollToBottom();
    }

    /**
     * Hide typing indicator
     */
    hideTypingIndicator() {
        const typingDiv = document.getElementById(`typing-${this.sessionId}`);
        if (typingDiv) {
            typingDiv.remove();
            this.isTyping = false;
        }
    }

    /**
     * Scroll chat panel to bottom to show latest message
     */
    scrollToBottom() {
        const panel = document.getElementById(`session-panel-${this.sessionId}`);
        if (panel) {
            panel.scrollTop = panel.scrollHeight;
        }
    }

    /**
     * Escape HTML to prevent XSS attacks
     * @param {string} text - Text to escape
     * @returns {string} Escaped HTML
     */
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Get message count for this session
     * @returns {number} Number of messages
     */
    getMessageCount() {
        return this.messages.length;
    }

    /**
     * Get all messages for this session
     * @returns {Array} Array of message objects
     */
    getMessages() {
        return [...this.messages];
    }

    /**
     * Clear all messages from this session
     */
    clearMessages() {
        this.messages = [];
        const panel = document.getElementById(`session-panel-${this.sessionId}`);
        if (panel) {
            panel.innerHTML = '';
        }
    }

    /**
     * Get session duration in seconds
     * @returns {number} Duration in seconds
     */
    getDuration() {
        return Math.floor((new Date() - this.createdAt) / 1000);
    }

    /**
     * Get formatted duration string
     * @returns {string} Duration as "MM:SS"
     */
    getFormattedDuration() {
        const duration = this.getDuration();
        const minutes = Math.floor(duration / 60);
        const seconds = duration % 60;
        return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    }
}

// ========================================
// SESSION MANAGEMENT FUNCTIONS
// ========================================

/**
 * Create a new session and add it to the UI
 * @param {string} sessionId - Unique session identifier
 * @param {string} type - Session type: 'web' or 'call'
 * @param {string} callerNumber - Phone number of caller (optional)
 * @returns {Session} The created session
 */
function createSession(sessionId, type = 'web', callerNumber = null) {
    console.log(`📞 Creating new ${type} session:`, sessionId, callerNumber ? `from ${callerNumber}` : '');
    
    if (sessions.has(sessionId)) {
        console.warn(`⚠️ Session ${sessionId} already exists`);
        return sessions.get(sessionId);
    }

    // Create session object
    const session = new Session(sessionId, type, callerNumber);
    sessions.set(sessionId, session);

    // Create tab
    createSessionTab(sessionId, type, callerNumber);

    // Create content panel
    createSessionPanel(sessionId);

    // Update session count
    updateSessionCount();

    // Auto-switch to new session if it's the first one
    if (sessions.size === 1) {
        switchToSession(sessionId);
    }

    // Hide empty state
    hideEmptyState();

    console.log(`✅ Session created: ${sessionId} (total: ${sessions.size})`);
    return session;
}

/**
 * Create a tab for a session
 * @param {string} sessionId - Session identifier
 * @param {string} type - Session type
 * @param {string} callerNumber - Phone number of caller (optional)
 */
function createSessionTab(sessionId, type, callerNumber = null) {
    const tabsContainer = document.getElementById('sessionTabs');
    if (!tabsContainer) return;

    const tab = document.createElement('div');
    tab.className = 'session-tab';
    tab.id = `session-tab-${sessionId}`;
    tab.dataset.sessionId = sessionId;

    const icon = type === 'call' ? '📞' : '💬';
    
    // Format display label
    let displayLabel;
    if (type === 'call' && callerNumber) {
        // Show formatted phone number for calls
        displayLabel = formatPhoneNumber(callerNumber);
    } else if (type === 'call') {
        // Fallback to short ID if no phone number
        const shortId = sessionId.substring(0, 8);
        displayLabel = `Call ${shortId}`;
    } else {
        // Web session
        const shortId = sessionId.substring(0, 8);
        displayLabel = `Web ${shortId}`;
    }

    tab.innerHTML = `
        <span class="tab-icon">${icon}</span>
        <span class="tab-label">${displayLabel}</span>
        <button class="tab-close" onclick="TranscriptManager.closeSession('${sessionId}')">✕</button>
    `;

    tab.addEventListener('click', (e) => {
        // Don't switch if clicking close button
        if (!e.target.classList.contains('tab-close')) {
            switchToSession(sessionId);
        }
    });

    tabsContainer.appendChild(tab);
}

/**
 * Format phone number for display
 * @param {string} phoneNumber - Phone number to format
 * @returns {string} Formatted phone number
 */
function formatPhoneNumber(phoneNumber) {
    if (!phoneNumber) return 'Unknown';
    
    // Remove any non-digit characters for processing
    const digits = phoneNumber.replace(/\D/g, '');
    
    // Format based on length
    if (digits.length === 12 && digits.startsWith('974')) {
        // Qatar format: +974 XXXX XXXX
        return `+974 ${digits.substring(3, 7)} ${digits.substring(7)}`;
    } else if (digits.length === 11 && digits.startsWith('1')) {
        // US/Canada format: +1 (XXX) XXX-XXXX
        return `+1 (${digits.substring(1, 4)}) ${digits.substring(4, 7)}-${digits.substring(7)}`;
    } else if (digits.length >= 10) {
        // International format: +XX XXXX...
        return `+${digits.substring(0, 2)} ${digits.substring(2)}`;
    } else {
        // Return as-is with + prefix if not already present
        return phoneNumber.startsWith('+') ? phoneNumber : `+${phoneNumber}`;
    }
}

/**
 * Create a content panel for a session
 * @param {string} sessionId - Session identifier
 */
function createSessionPanel(sessionId) {
    const contentContainer = document.getElementById('sessionContent');
    if (!contentContainer) return;

    const panel = document.createElement('div');
    panel.className = 'session-panel';
    panel.id = `session-panel-${sessionId}`;
    panel.dataset.sessionId = sessionId;
    panel.style.display = 'none'; // Hidden by default

    contentContainer.appendChild(panel);
}

/**
 * Switch to a different session
 * @param {string} sessionId - Session identifier to switch to
 */
function switchToSession(sessionId) {
    if (!sessions.has(sessionId)) {
        console.error(`❌ Cannot switch to non-existent session: ${sessionId}`);
        return;
    }

    console.log(`🔄 Switching to session: ${sessionId}`);

    // Deactivate current session
    if (activeSessionId) {
        const oldTab = document.getElementById(`session-tab-${activeSessionId}`);
        const oldPanel = document.getElementById(`session-panel-${activeSessionId}`);
        if (oldTab) oldTab.classList.remove('active');
        if (oldPanel) oldPanel.style.display = 'none';
    }

    // Activate new session
    activeSessionId = sessionId;
    const newTab = document.getElementById(`session-tab-${sessionId}`);
    const newPanel = document.getElementById(`session-panel-${sessionId}`);
    
    if (newTab) newTab.classList.add('active');
    if (newPanel) {
        newPanel.style.display = 'flex';
        
        // Re-render all messages for this session
        const session = sessions.get(sessionId);
        if (session) {
            newPanel.innerHTML = ''; // Clear panel
            session.messages.forEach(msg => session.renderMessage(msg));
            session.scrollToBottom();
        }
    }

    console.log(`✅ Switched to session: ${sessionId}`);
}

/**
 * Close a session and remove it from UI
 * @param {string} sessionId - Session identifier to close
 */
function closeSession(sessionId) {
    if (!sessions.has(sessionId)) {
        return;
    }

    console.log(`🗑️ Closing session: ${sessionId}`);

    // Remove tab
    const tab = document.getElementById(`session-tab-${sessionId}`);
    if (tab) tab.remove();

    // Remove panel
    const panel = document.getElementById(`session-panel-${sessionId}`);
    if (panel) panel.remove();

    // Remove from sessions map
    sessions.delete(sessionId);

    // Update session count
    updateSessionCount();

    // If this was the active session, switch to another or show empty state
    if (activeSessionId === sessionId) {
        activeSessionId = null;
        
        if (sessions.size > 0) {
            // Switch to first available session
            const firstSessionId = sessions.keys().next().value;
            switchToSession(firstSessionId);
        } else {
            // Show empty state
            showEmptyState();
        }
    }

    console.log(`✅ Session closed: ${sessionId} (remaining: ${sessions.size})`);
}

/**
 * Update the session count display
 */
function updateSessionCount() {
    const countElement = document.getElementById('sessionCount');
    if (countElement) {
        countElement.textContent = sessions.size;
    }
}

/**
 * Show the empty state message
 */
function showEmptyState() {
    const contentContainer = document.getElementById('sessionContent');
    if (!contentContainer) return;

    const emptyState = contentContainer.querySelector('.empty-state');
    if (emptyState) {
        emptyState.style.display = 'flex';
    }
}

/**
 * Hide the empty state message
 */
function hideEmptyState() {
    const contentContainer = document.getElementById('sessionContent');
    if (!contentContainer) return;

    const emptyState = contentContainer.querySelector('.empty-state');
    if (emptyState) {
        emptyState.style.display = 'none';
    }
}

/**
 * Get a session by ID
 * @param {string} sessionId - Session identifier
 * @returns {Session|null} The session or null if not found
 */
function getSession(sessionId) {
    return sessions.get(sessionId) || null;
}

/**
 * Get the currently active session
 * @returns {Session|null} The active session or null
 */
function getActiveSession() {
    return activeSessionId ? sessions.get(activeSessionId) : null;
}

/**
 * Get all sessions
 * @returns {Map<string, Session>} All sessions
 */
function getAllSessions() {
    return sessions;
}

/**
 * Get the active session ID
 * @returns {string|null} Active session ID or null
 */
function getActiveSessionId() {
    return activeSessionId;
}

/**
 * Set the active session ID (used by main app)
 * @param {string|null} sessionId - Session ID to set as active
 */
function setActiveSessionId(sessionId) {
    activeSessionId = sessionId;
}

/**
 * Check if a session exists
 * @param {string} sessionId - Session identifier
 * @returns {boolean} True if session exists
 */
function hasSession(sessionId) {
    return sessions.has(sessionId);
}

// ========================================
// PUBLIC API (TranscriptManager namespace)
// ========================================

window.TranscriptManager = {
    // Session management
    createSession,
    closeSession,
    switchToSession,
    getSession,
    getActiveSession,
    getAllSessions,
    getActiveSessionId,
    setActiveSessionId,
    hasSession,
    
    // UI helpers
    updateSessionCount,
    showEmptyState,
    hideEmptyState,
    
    // Session class for external use
    Session
};

console.log('📋 TranscriptManager module loaded');
