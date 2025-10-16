const toggleButton = document.getElementById('toggleButton');
const micButton = document.getElementById('micButton');
const callButton = document.getElementById('callButton');
const statusMessage = document.getElementById('statusMessage');
const reportDiv = document.getElementById('report');

let isRecording = false;
let isMuted = false;
let websocket = null;
let audioContext = null;
let mediaStream = null;
let mediaProcessor = null;
let audioQueueTime = 0;

// Monitor-only WebSocket for receiving phone call transcripts
// This stays connected even when not actively using web chat
let monitorWebSocket = null;

// Variables for client-side VAD (optional)
let speaking = false;
const VAD_THRESHOLD = 0.01; // Adjust this threshold as needed

// ========================================
// SESSION MANAGEMENT FOR LIVE TRANSCRIPTS
// Multi-session support with tabs
// ========================================

// Session storage - maps session IDs to Session objects
const sessions = new Map();
let activeSessionId = null;

/**
 * Session Class
 * Manages individual conversation session state and UI
 */
class Session {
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
     * Scroll session panel to bottom
     */
    scrollToBottom() {
        const content = document.getElementById('sessionContent');
        if (content) {
            setTimeout(() => {
                content.scrollTop = content.scrollHeight;
            }, 100);
        }
    }

    /**
     * Escape HTML to prevent XSS
     * @param {string} text - Raw text
     * @returns {string} - Escaped HTML
     */
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

/**
 * Create a new session
 * @param {string} sessionId - Unique session identifier
 * @param {string} type - 'web' or 'call'
 * @param {string} callerNumber - Phone number of caller (optional)
 * @returns {Session} - Created session object
 */
function createSession(sessionId, type = 'web', callerNumber = null) {
    console.log(`🆕 Creating session: ${sessionId} (${type})`, {
        callerNumber: callerNumber,
        callerNumberType: typeof callerNumber,
        callerNumberValue: callerNumber ? callerNumber : 'null/undefined'
    });
    
    const session = new Session(sessionId, type, callerNumber);
    sessions.set(sessionId, session);
    
    // Create UI elements
    createSessionTab(session);
    createSessionPanel(session);
    
    // Switch to new session
    switchToSession(sessionId);
    
    // Update session count
    updateSessionCount();
    
    return session;
}

/**
 * Create tab element for a session
 * @param {Session} session - Session object
 */
function createSessionTab(session) {
    const tabsContainer = document.getElementById('sessionTabs');
    if (!tabsContainer) return;

    const tab = document.createElement('div');
    tab.className = 'session-tab';
    tab.id = `tab-${session.sessionId}`;
    tab.setAttribute('data-session-id', session.sessionId);
    
    const icon = session.type === 'call' ? '📞' : '💬';
    
    // Format display label
    let displayLabel;
    if (session.type === 'call' && session.callerNumber) {
        // Show formatted phone number for calls
        displayLabel = formatPhoneNumber(session.callerNumber);
    } else if (session.type === 'call') {
        displayLabel = 'Phone Call';
    } else {
        displayLabel = 'Web Chat';
    }
    
    tab.innerHTML = `
        <span class="session-icon">${icon}</span>
        <span class="session-label">${displayLabel}</span>
        <button class="close-btn" onclick="closeSession('${session.sessionId}', event)" title="Close session">×</button>
    `;
    
    tab.addEventListener('click', (e) => {
        // Don't switch if clicking close button
        if (e.target.closest('.close-btn')) return;
        switchToSession(session.sessionId);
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
 * Create content panel for a session
 * @param {Session} session - Session object
 */
function createSessionPanel(session) {
    const contentContainer = document.getElementById('sessionContent');
    if (!contentContainer) return;

    // Hide empty state if visible
    const emptyState = contentContainer.querySelector('.empty-state');
    if (emptyState) {
        emptyState.style.display = 'none';
    }

    const panel = document.createElement('div');
    panel.className = 'session-panel';
    panel.id = `session-panel-${session.sessionId}`;
    panel.setAttribute('data-session-id', session.sessionId);
    
    contentContainer.appendChild(panel);
}

/**
 * Switch to a specific session
 * @param {string} sessionId - Session ID to activate
 */
function switchToSession(sessionId) {
    if (!sessions.has(sessionId)) {
        console.warn(`Session ${sessionId} not found`);
        return;
    }

    console.log(`Switching to session: ${sessionId}`);
    activeSessionId = sessionId;

    // Update tab active states
    document.querySelectorAll('.session-tab').forEach(tab => {
        const tabSessionId = tab.getAttribute('data-session-id');
        if (tabSessionId === sessionId) {
            tab.classList.add('active');
        } else {
            tab.classList.remove('active');
        }
    });

    // Update panel active states
    document.querySelectorAll('.session-panel').forEach(panel => {
        const panelSessionId = panel.getAttribute('data-session-id');
        if (panelSessionId === sessionId) {
            panel.classList.add('active');
        } else {
            panel.classList.remove('active');
        }
    });

    // Scroll to bottom of active session
    const session = sessions.get(sessionId);
    if (session) {
        session.scrollToBottom();
    }
}

/**
 * Close a session and clean up UI
 * @param {string} sessionId - Session ID to close
 * @param {Event} event - Click event (to stop propagation)
 */
function closeSession(sessionId, event) {
    if (event) {
        event.stopPropagation();
    }

    console.log(`Closing session: ${sessionId}`);

    // Remove from sessions map
    sessions.delete(sessionId);

    // Remove UI elements
    const tab = document.getElementById(`tab-${sessionId}`);
    const panel = document.getElementById(`session-panel-${sessionId}`);
    
    if (tab) tab.remove();
    if (panel) panel.remove();

    // If this was the active session, switch to another or show empty state
    if (activeSessionId === sessionId) {
        const remainingSessions = Array.from(sessions.keys());
        if (remainingSessions.length > 0) {
            switchToSession(remainingSessions[0]);
        } else {
            activeSessionId = null;
            showEmptyState();
        }
    }

    // Update session count
    updateSessionCount();
}

/**
 * Update session count badge
 */
function updateSessionCount() {
    const countSpan = document.getElementById('sessionCount');
    if (countSpan) {
        countSpan.textContent = sessions.size;
    }
}

/**
 * Show empty state when no sessions exist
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
 * Connect monitor WebSocket to receive phone call transcripts
 * This stays connected in the background even when not using web chat
 */
function connectMonitorWebSocket() {
    // Don't reconnect if already connected
    if (monitorWebSocket && monitorWebSocket.readyState === WebSocket.OPEN) {
        console.log('Monitor WebSocket already connected');
        return;
    }

    const mainHost = window.location.host;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    
    console.log('Connecting monitor WebSocket for phone call transcripts...');
    monitorWebSocket = new WebSocket(`${protocol}//${mainHost}/ws/monitor`);

    monitorWebSocket.onopen = () => {
        console.log('✅ Monitor WebSocket connected - ready to receive phone call transcripts');
    };

    monitorWebSocket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        console.log('📞 Monitor received message:', message.type, message);
        
        // Handle transcript updates for phone calls
        handleWebSocketMessage(message);
    };

    monitorWebSocket.onclose = () => {
        console.log('Monitor WebSocket closed - will reconnect in 5 seconds');
        // Auto-reconnect after 5 seconds
        setTimeout(connectMonitorWebSocket, 5000);
    };

    monitorWebSocket.onerror = (event) => {
        console.error('Monitor WebSocket error:', event);
    };
}

async function startRecording() {
    isRecording = true;
    isMuted = false;
    toggleButton.textContent = 'Stop Conversation';
    statusMessage.textContent = 'Recording...';
    
    // CREATE WEB CHAT SESSION - Generate unique session ID
    const webSessionId = `web-${Date.now()}`;
    createSession(webSessionId, 'web');
    
    // Add initial system message
    const activeSession = sessions.get(webSessionId);
    if (activeSession) {
        activeSession.addMessage('system', 'Connection established. Start speaking to begin conversation.');
    }
    
    // Show the mic button
    micButton.style.display = 'inline-block';
    micButton.innerHTML = `<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
        <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z"/>
        <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/>
    </svg>`;
    micButton.classList.remove('muted');

    // Initialize AudioContext if not already done
    if (!audioContext) {
        audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 24000 });
        audioQueueTime = audioContext.currentTime;
    }

    // Open WebSocket connection
    const mainHost = window.location.host;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    websocket = new WebSocket(`${protocol}//${mainHost}/realtime`);

    websocket.onopen = () => {
        console.log('WebSocket connection opened');
        // Send session update with all required parameters
        const sessionUpdate = {
            type: 'session.update',
            session: {
                turn_detection: {
                    type: 'server_vad',
                    threshold: 0.7,          // Adjust if necessary
                    prefix_padding_ms: 400,  // Adjust if necessary
                    silence_duration_ms: 700 // Adjust as needed
                },
                // If you want to enable input audio transcription
                // input_audio_transcription: {
                //     model: 'whisper-1'
                // }
                // Do not include 'tools' and 'tool_choice'; backend will handle them
                // Other parameters like 'temperature' and 'max_response_output_tokens' can be set here if needed
            }
        };
        websocket.send(JSON.stringify(sessionUpdate));
    };

    websocket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        console.log('Received message:', message);
        handleWebSocketMessage(message);
    };

    websocket.onclose = () => {
        console.log('WebSocket connection closed');
        
        // Add disconnection message to active session
        if (activeSessionId && sessions.has(activeSessionId)) {
            const session = sessions.get(activeSessionId);
            session.addMessage('system', 'Connection closed.');
        }
        
        if (isRecording) {
            stopRecording();
        }
    };

    websocket.onerror = (event) => {
        console.error('WebSocket error:', event);
    };

    // Start recording audio
    mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const source = audioContext.createMediaStreamSource(mediaStream);

    mediaProcessor = audioContext.createScriptProcessor(4096, 1, 1);
    source.connect(mediaProcessor);
    mediaProcessor.connect(audioContext.destination);

    mediaProcessor.onaudioprocess = (e) => {
        const inputData = e.inputBuffer.getChannelData(0);
        
        // Only send audio if not muted
        if (!isMuted) {
            // Convert Float32Array to Int16Array
            const int16Data = float32ToInt16(inputData);
            // Convert to Base64
            const base64Audio = int16ToBase64(int16Data);
            // Send audio data to server
            const audioCommand = {
                type: 'input_audio_buffer.append',
                audio: base64Audio
            };
            websocket.send(JSON.stringify(audioCommand));
        }

        // Optional: Client-side VAD for immediate interruption handling (can be removed, as we now handle the "input_audio_buffer.speech_started" event)
        // const isUserSpeaking = detectSpeech(inputData);
        // if (isUserSpeaking && !speaking) {
        //     speaking = true;
        //     console.log('User started speaking');
        //     // Stop assistant's audio playback
        //     //stopAssistantAudio();
        // } else if (!isUserSpeaking && speaking) {
        //     speaking = false;
        //     console.log('User stopped speaking');
        // }
    };
}

function stopRecording() {
    isRecording = false;
    isMuted = false;
    toggleButton.textContent = 'Live in-app AI Agent';
    statusMessage.textContent = 'Stopped';
    
    // Hide the mic button
    micButton.style.display = 'none';

    stopAssistantAudio();

    if (mediaProcessor) {
        mediaProcessor.disconnect();
        mediaProcessor.onaudioprocess = null;
    }

    if (mediaStream) {
        mediaStream.getTracks().forEach(track => track.stop());
        mediaStream = null;
    }

    if (websocket) {
        websocket.close();
        websocket = null;
    }
}

function onToggleListening() {
    if (!isRecording) {
        startRecording();
    } else {
        stopRecording();
    }
}

function toggleMicrophone() {
    if (!isRecording) return; // Only work when recording is active
    
    isMuted = !isMuted;
    
    if (isMuted) {
        // Muted microphone with slash
        micButton.innerHTML = `<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z"/>
            <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/>
            <line x1="3" y1="3" x2="21" y2="21" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
        </svg>`;
        micButton.classList.add('muted');
        statusMessage.textContent = 'Muted';
    } else {
        // Active microphone
        micButton.innerHTML = `<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z"/>
            <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/>
        </svg>`;
        micButton.classList.remove('muted');
        statusMessage.textContent = 'Listening...';
    }
}

function onCallButton() {
    const phonenumber = document.getElementById('phonenumber').value;
    
    theUrl = `${window.location.origin}/call`
    
    fetch(theUrl, {
        method : "POST",
        body : JSON.stringify({
            number: phonenumber
        })
    })
}

toggleButton.addEventListener('click', onToggleListening);
micButton.addEventListener('click', toggleMicrophone);

if (callButton) {
  callButton.addEventListener('click', onCallButton);
}

function handleWebSocketMessage(message) {
    switch (message.type) {
        case 'response.audio.delta':
            // Play audio delta
            if (message.delta) {
                playAudio(message.delta);
            }
            break;
            
        case 'response.done':
            // Conversation response is complete
            console.log('Response done');
            // Hide typing indicator if active
            if (activeSessionId && sessions.has(activeSessionId)) {
                const session = sessions.get(activeSessionId);
                session.hideTypingIndicator();
            }
            break;
            
        case 'response.audio_transcript.delta':
            // AI assistant is speaking - show typing indicator
            if (activeSessionId && sessions.has(activeSessionId)) {
                const session = sessions.get(activeSessionId);
                if (!session.isTyping) {
                    session.showTypingIndicator('assistant');
                }
            }
            break;
            
        case 'response.audio_transcript.done':
            // AI assistant finished speaking - add complete message
            if (activeSessionId && sessions.has(activeSessionId) && message.transcript) {
                const session = sessions.get(activeSessionId);
                session.hideTypingIndicator();
                session.addMessage('assistant', message.transcript);
            }
            break;
            
        case 'conversation.item.input_audio_transcription.completed':
            // User speech transcription completed - add to transcript
            if (activeSessionId && sessions.has(activeSessionId) && message.transcript) {
                const session = sessions.get(activeSessionId);
                session.addMessage('user', message.transcript);
            }
            break;
            
        case 'extension.transcript_update':
            // CUSTOM MESSAGE TYPE FROM BACKEND - Real-time transcript update
            // Used for phone calls and human agent messages
            console.log('📝 Transcript update received - FULL MESSAGE:', message);
            console.log('📝 Transcript update details:', {
                role: message.role,
                text: message.text?.substring(0, 50) + '...',
                session_id: message.session_id,
                caller_number: message.caller_number,
                caller_number_exists: 'caller_number' in message,
                is_typing: message.is_typing,
                allKeys: Object.keys(message)
            });
            
            // Use session_id if available, otherwise use caller_number as session ID
            const effectiveSessionId = message.session_id || message.caller_number;
            
            if (effectiveSessionId && message.role && message.text) {
                // Check if session exists, create if needed (for phone calls)
                if (!sessions.has(effectiveSessionId)) {
                    console.log('📞 Creating new call session with caller:', {
                        sessionId: effectiveSessionId,
                        callerNumber: message.caller_number,
                        willPassToCreate: message.caller_number || null
                    });
                    createSession(effectiveSessionId, 'call', message.caller_number || null);
                }
                
                const session = sessions.get(effectiveSessionId);
                if (session) {
                    console.log(`✅ Adding message to session ${effectiveSessionId}: [${message.role}] ${message.text?.substring(0, 30)}...`);
                    console.log(`   Session caller number: ${session.callerNumber}`);
                    
                    // Handle typing indicator for agents
                    if (message.role === 'agent' && message.is_typing) {
                        session.showTypingIndicator('agent');
                    } else if (message.role === 'agent' && !message.is_typing) {
                        session.hideTypingIndicator();
                        if (message.text) {
                            session.addMessage('agent', message.text);
                        }
                    } else {
                        // Add message for user, assistant, or system
                        session.addMessage(message.role, message.text);
                    }
                } else {
                    console.error('❌ Session not found after creation:', effectiveSessionId);
                }
            } else {
                console.warn('⚠️ Transcript update missing required fields:', {
                    has_session: !!effectiveSessionId,
                    has_role: !!message.role,
                    has_text: !!message.text
                });
            }
            break;
            
        case 'extension.middle_tier_tool_response':
            // Handle tool response
            if (message.tool_name === 'generate_report') {
                const report = JSON.parse(message.tool_result);
                displayReport(report);
            }
            break;
            
        case "input_audio_buffer.speech_started":
            // User started speaking and interrupted the AI
            // In this case, we don't want to send the unplayed audio buffer to the client anymore and clear the buffer audio.
            stopAssistantAudio();
            break;
            
        case 'error':
            console.error('Error message from server:', JSON.stringify(message, null, 2));
            // Add error to active session if exists
            if (activeSessionId && sessions.has(activeSessionId)) {
                const session = sessions.get(activeSessionId);
                session.addMessage('system', `Error: ${message.message || 'Unknown error'}`);
            }
            break;
            
        default:
            // Ignore OpenAI protocol messages (session.created, session.updated, etc.)
            // These are sent by /realtime endpoint but not relevant for monitoring
            if (message.type && message.type.startsWith('session.')) {
                // Silently ignore session management messages
                return;
            }
            console.log('Unhandled message type:', message.type);
    }
}

let assistantAudioSources = [];

function playAudio(base64Audio) {
    const binary = atob(base64Audio);
    const len = binary.length;
    const bytes = new Uint8Array(len);
    for (let i = 0; i < len; i++) {
        bytes[i] = binary.charCodeAt(i);
    }
    const int16Array = new Int16Array(bytes.buffer);

    // Convert Int16Array to Float32Array
    const float32Array = int16ToFloat32(int16Array);

    // Create an AudioBuffer and play it
    if (!audioContext) {
        audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 24000 });
        audioQueueTime = audioContext.currentTime;
    }

    const audioBuffer = audioContext.createBuffer(1, float32Array.length, 24000);
    audioBuffer.copyToChannel(float32Array, 0);

    const source = audioContext.createBufferSource();
    source.buffer = audioBuffer;
    source.connect(audioContext.destination);

    // Schedule the audio chunk to play at the correct time
    const currentTime = audioContext.currentTime;
    const startTime = Math.max(audioQueueTime, currentTime + 0.1); // Slight delay to prevent overlap
    source.start(startTime);

    // Keep track of audio sources
    assistantAudioSources.push(source);

    // Update the audioQueueTime to the end of this buffer
    audioQueueTime = startTime + audioBuffer.duration;

    source.onended = () => {
        // Remove source from array when it finishes playing
        assistantAudioSources = assistantAudioSources.filter(s => s !== source);
    };
}

function stopAssistantAudio() {
    // Stop all assistant audio sources
    assistantAudioSources.forEach(source => {
        try {
            source.stop();
        } catch (e) {
            console.error('Error stopping audio source:', e);
        }
    });
    assistantAudioSources = [];
    audioQueueTime = audioContext.currentTime;
}

function displayReport(report) {
    reportDiv.textContent = JSON.stringify(report, null, 2);
}

function float32ToInt16(float32Array) {
    const int16Array = new Int16Array(float32Array.length);
    for (let i = 0; i < float32Array.length; i++) {
        let s = Math.max(-1, Math.min(1, float32Array[i]));
        int16Array[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
    }
    return int16Array;
}

function int16ToBase64(int16Array) {
    const byteArray = new Uint8Array(int16Array.buffer);
    let binary = '';
    for (let i = 0; i < byteArray.byteLength; i++) {
        binary += String.fromCharCode(byteArray[i]);
    }
    return btoa(binary);
}

function int16ToFloat32(int16Array) {
    const float32Array = new Float32Array(int16Array.length);
    for (let i = 0; i < int16Array.length; i++) {
        let int = int16Array[i];
        // Convert back to float
        let float = int < 0 ? int / 0x8000 : int / 0x7FFF;
        float32Array[i] = float;
    }
    return float32Array;
}

function detectSpeech(inputData) {
    // Calculate the root mean square (RMS) of the inputData
    let sumSquares = 0;
    for (let i = 0; i < inputData.length; i++) {
        sumSquares += inputData[i] * inputData[i];
    }
    const rms = Math.sqrt(sumSquares / inputData.length);
    return rms > VAD_THRESHOLD;
}

function updateVoiceOnServer(selectedVoice) {
    fetch('/update-voice', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ voice: selectedVoice }),
    });
}

// ========================================
// PAGE LOAD INITIALIZATION
// ========================================

// Connect monitor WebSocket when page loads to receive phone call transcripts
window.addEventListener('DOMContentLoaded', () => {
    console.log('Page loaded - connecting monitor WebSocket for phone call transcripts');
    connectMonitorWebSocket();
});