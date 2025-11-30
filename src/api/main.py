"""Main FastAPI application."""

import os
import logging
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

from ..config import get_config
from ..db import init_db, get_generation
from .auth import router as auth_router
from .generate import router as generate_router
from .preferences import router as preferences_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize app
app = FastAPI(
    title="AppGen",
    description="LLM-driven front-end code generation agent",
    version="2.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(generate_router)
app.include_router(preferences_router)


@app.on_event("startup")
async def startup():
    """Initialize database on startup."""
    logger.info("Initializing database...")
    init_db()
    logger.info("Database initialized")


@app.get("/", response_class=HTMLResponse)
async def index():
    """Main UI for AppGen with live generation progress."""
    return """
<!DOCTYPE html>
<html>
<head>
    <title>AppGen</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0f0f1a; min-height: 100vh; color: #fff; }
        .container { max-width: 1400px; margin: 0 auto; padding: 20px; }
        header { display: flex; justify-content: space-between; align-items: center; padding: 15px 0; border-bottom: 1px solid #2a2a3a; margin-bottom: 20px; }
        .logo { font-size: 1.6em; font-weight: 700; color: #e94560; }
        .user-email { color: #888; margin-right: 10px; font-size: 14px; }
        button { background: #e94560; color: white; border: none; padding: 10px 20px; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: 600; transition: all 0.2s; }
        button:hover { background: #ff6b6b; }
        button.secondary { background: #2a2a3a; }
        button.secondary:hover { background: #3a3a4a; }
        button.small { padding: 6px 12px; font-size: 12px; }
        button:disabled { opacity: 0.5; cursor: not-allowed; }
        input, textarea { background: #1a1a2e; border: 1px solid #2a2a3a; color: #fff; padding: 12px 16px; border-radius: 6px; font-size: 14px; width: 100%; }
        input:focus, textarea:focus { outline: none; border-color: #e94560; }
        .auth-form { max-width: 400px; margin: 100px auto; padding: 40px; background: #1a1a2e; border-radius: 12px; }
        .auth-form h2 { margin-bottom: 30px; text-align: center; }
        .auth-form input { margin-bottom: 15px; }
        .auth-form button { width: 100%; margin-top: 10px; }
        .auth-toggle { text-align: center; margin-top: 20px; color: #888; }
        .auth-toggle a { color: #e94560; cursor: pointer; }
        .main-content { display: none; }
        .main-content.active { display: block; }

        /* Prompt Section */
        .prompt-section { background: #1a1a2e; padding: 20px; border-radius: 12px; margin-bottom: 20px; }
        .prompt-input { display: flex; gap: 15px; }
        .prompt-input textarea { flex: 1; min-height: 50px; resize: vertical; }

        /* Progress Section */
        .progress-section { display: none; background: #1a1a2e; border-radius: 12px; margin-bottom: 20px; overflow: hidden; }
        .progress-section.active { display: block; }
        .progress-header { padding: 15px 20px; border-bottom: 1px solid #2a2a3a; display: flex; justify-content: space-between; align-items: center; }
        .progress-header h3 { font-size: 1.1em; }
        .phase-indicator { display: flex; gap: 8px; align-items: center; }
        .phase { padding: 4px 12px; border-radius: 20px; font-size: 12px; background: #2a2a3a; color: #888; }
        .phase.active { background: #e94560; color: white; }
        .phase.done { background: #1a3a2a; color: #4ade80; }

        /* Collapsible Sections */
        .collapsible { border-top: 1px solid #2a2a3a; }
        .collapsible-header { padding: 12px 20px; cursor: pointer; display: flex; justify-content: space-between; align-items: center; background: #151525; }
        .collapsible-header:hover { background: #1a1a30; }
        .collapsible-content { display: none; padding: 15px 20px; max-height: 300px; overflow-y: auto; }
        .collapsible.open .collapsible-content { display: block; }
        .collapsible-header .arrow { transition: transform 0.2s; }
        .collapsible.open .arrow { transform: rotate(90deg); }

        /* Journey/Test Items */
        .item-list { display: flex; flex-direction: column; gap: 10px; }
        .item { background: #0f0f1a; padding: 12px; border-radius: 8px; border-left: 3px solid #e94560; }
        .item-title { font-weight: 600; margin-bottom: 5px; }
        .item-detail { font-size: 13px; color: #aaa; }
        .test-item { border-left-color: #4ade80; }
        .test-item.failed { border-left-color: #f87171; }

        /* Iteration Tabs */
        .iteration-section { border-top: 1px solid #2a2a3a; }
        .iteration-tabs { display: flex; padding: 0 20px; background: #151525; overflow-x: auto; }
        .iteration-tab { padding: 12px 20px; cursor: pointer; border-bottom: 2px solid transparent; white-space: nowrap; font-size: 13px; color: #888; }
        .iteration-tab:hover { color: #fff; }
        .iteration-tab.active { border-bottom-color: #e94560; color: #fff; }
        .iteration-tab .score { margin-left: 8px; padding: 2px 6px; border-radius: 4px; font-size: 11px; background: #2a2a3a; }
        .iteration-tab .score.good { background: #1a3a2a; color: #4ade80; }
        .iteration-tab .score.bad { background: #3a1a1a; color: #f87171; }

        /* Iteration Content - portrait phone view */
        .iteration-content { display: none; }
        .iteration-content.active { display: flex; justify-content: center; gap: 20px; padding: 20px; }
        .iteration-preview { width: 280px; background: #fff; height: 500px; border-radius: 12px; flex-shrink: 0; }
        .iteration-preview iframe { width: 100%; height: 100%; border: none; border-radius: 12px; }
        .iteration-details { width: 300px; padding: 15px; background: #0f0f1a; border-radius: 12px; overflow-y: auto; max-height: 500px; }
        .detail-section { margin-bottom: 15px; }
        .detail-section h4 { font-size: 12px; color: #888; margin-bottom: 8px; text-transform: uppercase; }
        .error-list { display: flex; flex-direction: column; gap: 5px; }
        .error-item { font-size: 12px; padding: 8px; background: #3a1a1a; border-radius: 4px; color: #f87171; }
        .success-item { background: #1a3a2a; color: #4ade80; }

        /* Apps Grid */
        .apps-section h2 { margin-bottom: 15px; display: flex; justify-content: space-between; align-items: center; font-size: 1.1em; }
        .apps-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 15px; }
        .app-card { background: #1a1a2e; border-radius: 12px; overflow: hidden; transition: transform 0.2s; cursor: pointer; }
        .app-card:hover { transform: translateY(-3px); }
        .app-preview { height: 160px; background: #fff; }
        .app-preview iframe { width: 100%; height: 100%; border: none; pointer-events: none; }
        .app-info { padding: 15px; }
        .app-prompt { font-size: 13px; color: #ccc; margin-bottom: 8px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
        .app-meta { display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: #666; }
        .app-score { background: #2a2a3a; padding: 3px 6px; border-radius: 4px; }
        .empty-state { text-align: center; padding: 40px; color: #666; }
        .spinner { display: inline-block; width: 14px; height: 14px; border: 2px solid #fff; border-top-color: transparent; border-radius: 50%; animation: spin 0.8s linear infinite; margin-right: 6px; }
        @keyframes spin { to { transform: rotate(360deg); } }

        /* Modal for viewing apps - phone viewport (375x667 iPhone size) */
        .modal { display: none; position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.9); z-index: 1000; }
        .modal.active { display: flex; justify-content: center; align-items: center; }
        .modal-content { background: #1a1a2e; border-radius: 24px; width: 320px; display: flex; flex-direction: column; box-shadow: 0 0 0 8px #333, 0 0 0 10px #111; }
        .modal-header { padding: 10px 15px; border-bottom: 1px solid #2a2a3a; display: flex; justify-content: space-between; align-items: center; flex-shrink: 0; }
        .modal-header h3 { font-size: 12px; color: #888; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 220px; }
        .modal-close { background: none; border: none; color: #666; font-size: 20px; cursor: pointer; padding: 0; line-height: 1; }
        .modal-close:hover { color: #fff; }
        .modal-app-frame { background: #fff; overflow: hidden; height: 568px; }
        .modal-app-frame iframe { width: 100%; height: 100%; border: none; }
        .modal-actions { padding: 10px 15px; border-top: 1px solid #2a2a3a; display: flex; gap: 8px; justify-content: center; flex-shrink: 0; }
        .btn-delete { background: #dc2626; }
        .btn-delete:hover { background: #ef4444; }
    </style>
</head>
<body>
    <div class="container">
        <div id="authSection" class="auth-form">
            <h2 id="authTitle">Sign In</h2>
            <input type="email" id="emailInput" placeholder="Email">
            <input type="password" id="passwordInput" placeholder="Password">
            <button id="authBtn" onclick="handleAuth()">Sign In</button>
            <div class="auth-toggle">
                <span id="authToggleText">Don't have an account?</span>
                <a id="authToggleLink" onclick="toggleAuthMode()">Register</a>
            </div>
        </div>

        <div id="mainContent" class="main-content">
            <header>
                <div class="logo">AppGen</div>
                <div style="display:flex;align-items:center;gap:10px;">
                    <span class="user-email" id="userEmail"></span>
                    <button class="secondary small" onclick="logout()">Sign Out</button>
                </div>
            </header>

            <div class="prompt-section">
                <div class="prompt-input">
                    <textarea id="promptInput" placeholder="Describe your app... e.g., 'Build a reaction-speed game that gets harder over time'"></textarea>
                    <button id="generateBtn" onclick="generateApp()">Generate</button>
                </div>
            </div>

            <div id="progressSection" class="progress-section">
                <div class="progress-header">
                    <h3 id="progressTitle">Generating...</h3>
                    <div class="phase-indicator">
                        <span class="phase" data-phase="journeys">Journeys</span>
                        <span class="phase" data-phase="tests">Tests</span>
                        <span class="phase" data-phase="coding">Coding</span>
                        <span class="phase" data-phase="analyzing">Analysis</span>
                        <span class="phase" data-phase="judging">Judge</span>
                    </div>
                </div>

                <div id="journeysSection" class="collapsible">
                    <div class="collapsible-header" onclick="toggleCollapsible(this)">
                        <span>User Journeys <span id="journeyCount">(0)</span></span>
                        <span class="arrow">▶</span>
                    </div>
                    <div class="collapsible-content">
                        <div id="journeysList" class="item-list"></div>
                    </div>
                </div>

                <div id="testsSection" class="collapsible">
                    <div class="collapsible-header" onclick="toggleCollapsible(this)">
                        <span>Tests <span id="testCount">(0)</span></span>
                        <span class="arrow">▶</span>
                    </div>
                    <div class="collapsible-content">
                        <div id="testsList" class="item-list"></div>
                    </div>
                </div>

                <div id="iterationSection" class="iteration-section" style="display:none;">
                    <div class="iteration-tabs" id="iterationTabs"></div>
                    <div id="iterationContents"></div>
                </div>
            </div>

            <div class="apps-section">
                <h2>Your Apps <button class="secondary small" onclick="loadApps()">Refresh</button></h2>
                <div id="appsGrid" class="apps-grid"></div>
            </div>
        </div>
    </div>

    <div id="appModal" class="modal" onclick="if(event.target===this)closeModal()">
        <div class="modal-content">
            <div class="modal-header">
                <h3 id="modalTitle">App</h3>
                <button class="modal-close" onclick="closeModal()">&times;</button>
            </div>
            <div id="modalBody" class="modal-app-frame"></div>
            <div class="modal-actions">
                <button class="secondary small" id="modalCopyBtn">Copy Code</button>
                <button class="btn-delete small" id="modalDeleteBtn">Delete</button>
            </div>
        </div>
    </div>

    <script>
        let token = localStorage.getItem('appgen_token');
        let userEmail = localStorage.getItem('appgen_email');
        let isLoginMode = true;
        let pollingInterval = null;
        let currentGenId = null;
        let iterationData = [];

        if (token) { showMainContent(); loadApps(); }

        function toggleAuthMode() {
            isLoginMode = !isLoginMode;
            document.getElementById('authTitle').textContent = isLoginMode ? 'Sign In' : 'Register';
            document.getElementById('authBtn').textContent = isLoginMode ? 'Sign In' : 'Register';
            document.getElementById('authToggleText').textContent = isLoginMode ? "Don't have an account?" : "Already have an account?";
            document.getElementById('authToggleLink').textContent = isLoginMode ? 'Register' : 'Sign In';
        }

        async function handleAuth() {
            const email = document.getElementById('emailInput').value;
            const password = document.getElementById('passwordInput').value;
            if (!email || !password) { alert('Please enter email and password'); return; }
            const endpoint = isLoginMode ? '/auth/login' : '/auth/register';
            try {
                const res = await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) });
                const data = await res.json();
                if (!res.ok) { alert(data.detail || 'Authentication failed'); return; }
                if (!isLoginMode) { isLoginMode = true; toggleAuthMode(); alert('Registration successful! Please sign in.'); return; }
                token = data.token; userEmail = data.email;
                localStorage.setItem('appgen_token', token);
                localStorage.setItem('appgen_email', userEmail);
                showMainContent(); loadApps();
            } catch (e) { alert('Error: ' + e.message); }
        }

        function showMainContent() {
            document.getElementById('authSection').style.display = 'none';
            document.getElementById('mainContent').classList.add('active');
            document.getElementById('userEmail').textContent = userEmail;
        }

        function logout() {
            token = null; userEmail = null;
            localStorage.removeItem('appgen_token');
            localStorage.removeItem('appgen_email');
            document.getElementById('authSection').style.display = 'block';
            document.getElementById('mainContent').classList.remove('active');
            if (pollingInterval) clearInterval(pollingInterval);
        }

        function toggleCollapsible(el) {
            el.parentElement.classList.toggle('open');
        }

        async function generateApp() {
            const prompt = document.getElementById('promptInput').value.trim();
            if (!prompt) { alert('Please enter a prompt'); return; }

            const btn = document.getElementById('generateBtn');
            btn.disabled = true;
            btn.innerHTML = '<span class="spinner"></span>Starting...';

            // Reset progress UI
            iterationData = [];
            document.getElementById('progressSection').classList.add('active');
            document.getElementById('progressTitle').textContent = 'Starting generation...';
            document.getElementById('journeysList').innerHTML = '';
            document.getElementById('testsList').innerHTML = '';
            document.getElementById('journeyCount').textContent = '(0)';
            document.getElementById('testCount').textContent = '(0)';
            document.getElementById('iterationTabs').innerHTML = '';
            document.getElementById('iterationContents').innerHTML = '';
            document.getElementById('iterationSection').style.display = 'none';
            document.querySelectorAll('.phase').forEach(p => p.classList.remove('active', 'done'));

            try {
                const res = await fetch('/api/generate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
                    body: JSON.stringify({ prompt })
                });
                const data = await res.json();
                if (!res.ok) throw new Error(data.detail || 'Generation failed');
                currentGenId = data.id;
                pollGeneration(data.id);
            } catch (e) {
                document.getElementById('progressTitle').textContent = 'Error: ' + e.message;
                btn.disabled = false;
                btn.textContent = 'Generate';
            }
        }

        async function pollGeneration(genId) {
            const btn = document.getElementById('generateBtn');

            pollingInterval = setInterval(async () => {
                try {
                    const res = await fetch('/api/generate/' + genId, { headers: { 'Authorization': 'Bearer ' + token } });
                    const data = await res.json();

                    updateProgress(data);

                    if (data.status === 'completed') {
                        clearInterval(pollingInterval);
                        document.getElementById('progressTitle').textContent = 'Complete! Score: ' + (data.score?.toFixed(1) || 'N/A') + '/10';
                        document.querySelectorAll('.phase').forEach(p => p.classList.add('done'));
                        btn.disabled = false;
                        btn.textContent = 'Generate';
                        document.getElementById('promptInput').value = '';
                        loadApps();
                    } else if (data.status === 'failed') {
                        clearInterval(pollingInterval);
                        document.getElementById('progressTitle').textContent = 'Failed: ' + (data.error || 'Unknown error');
                        btn.disabled = false;
                        btn.textContent = 'Generate';
                    }
                } catch (e) {
                    clearInterval(pollingInterval);
                    document.getElementById('progressTitle').textContent = 'Polling error: ' + e.message;
                    btn.disabled = false;
                    btn.textContent = 'Generate';
                }
            }, 30000);
        }

        function updateProgress(data) {
            // Update phase indicator
            const phases = ['journeys', 'tests', 'coding', 'analyzing', 'testing', 'judging'];
            const currentPhase = data.phase || '';
            document.querySelectorAll('.phase').forEach(p => {
                const phase = p.dataset.phase;
                const phaseIndex = phases.indexOf(phase);
                const currentIndex = phases.indexOf(currentPhase);
                if (currentPhase === phase || (phase === 'coding' && ['coding', 'analyzing', 'testing', 'iteration_complete'].includes(currentPhase))) {
                    p.classList.add('active');
                    p.classList.remove('done');
                } else if (phaseIndex < currentIndex || (currentPhase === 'complete' || currentPhase === 'judging')) {
                    p.classList.remove('active');
                    p.classList.add('done');
                }
            });

            document.getElementById('progressTitle').textContent = getPhaseText(data.phase, data.iterations);

            // Update journeys
            if (data.journeys && data.journeys.length > 0) {
                document.getElementById('journeyCount').textContent = '(' + data.journeys.length + ')';
                document.getElementById('journeysList').innerHTML = data.journeys.map((j, i) => `
                    <div class="item">
                        <div class="item-title">${i + 1}. ${escapeHtml(j.journey_name || j.name || 'Journey ' + (i+1))}</div>
                        <div class="item-detail">${escapeHtml(j.description || j.steps?.join(' → ') || '')}</div>
                    </div>
                `).join('');
            }

            // Update tests
            if (data.tests && data.tests.length > 0) {
                document.getElementById('testCount').textContent = '(' + data.tests.length + ')';
                document.getElementById('testsList').innerHTML = data.tests.map((t, i) => `
                    <div class="item test-item">
                        <div class="item-title">${escapeHtml(t.test_name || t.name || 'Test ' + (i+1))}</div>
                        <div class="item-detail">${escapeHtml(t.description || t.assertion || '')}</div>
                    </div>
                `).join('');
            }

            // Update iterations
            if (data.iteration_history && data.iteration_history.length > 0) {
                document.getElementById('iterationSection').style.display = 'block';
                iterationData = data.iteration_history;
                renderIterationTabs();
            }
        }

        function getPhaseText(phase, iteration) {
            const texts = {
                'initializing': 'Initializing...',
                'preferences': 'Loading preferences...',
                'journeys': 'Generating user journeys...',
                'tests': 'Generating tests...',
                'coding': 'Writing code (iteration ' + (iteration || 1) + ')...',
                'analyzing': 'Running static analysis...',
                'testing': 'Running tests...',
                'iteration_complete': 'Iteration ' + (iteration || 1) + ' complete',
                'judging': 'Evaluating with LLM judge...',
                'storing': 'Saving successful pattern...',
                'complete': 'Generation complete!',
                'error': 'Error occurred'
            };
            return texts[phase] || 'Processing...';
        }

        function renderIterationTabs() {
            const tabs = document.getElementById('iterationTabs');
            const contents = document.getElementById('iterationContents');

            tabs.innerHTML = iterationData.map((iter, i) => {
                const scoreClass = iter.score >= 0.7 ? 'good' : iter.score >= 0.3 ? '' : 'bad';
                return `<div class="iteration-tab ${i === iterationData.length - 1 ? 'active' : ''}" onclick="showIteration(${i})">
                    Iteration ${iter.iteration}
                    <span class="score ${scoreClass}">${Math.round((iter.score || 0) * 100)}%</span>
                </div>`;
            }).join('');

            contents.innerHTML = iterationData.map((iter, i) => `
                <div class="iteration-content ${i === iterationData.length - 1 ? 'active' : ''}" data-iter="${i}">
                    <div class="iteration-preview">
                        <iframe id="iter-frame-${i}" sandbox="allow-scripts allow-same-origin"></iframe>
                    </div>
                    <div class="iteration-details">
                        <div class="detail-section">
                            <h4>Status</h4>
                            <div class="error-list">
                                <div class="error-item ${iter.static_passed ? 'success-item' : ''}">
                                    Static: ${iter.static_passed ? 'Passed' : 'Failed'}
                                </div>
                                <div class="error-item ${iter.runtime_passed ? 'success-item' : ''}">
                                    Runtime: ${iter.tests_passed || 0}/${iter.tests_total || 0} tests
                                </div>
                            </div>
                        </div>
                        ${(iter.static_errors && iter.static_errors.length) ? `
                        <div class="detail-section">
                            <h4>Static Errors</h4>
                            <div class="error-list">
                                ${iter.static_errors.slice(0, 5).map(e => `<div class="error-item">${escapeHtml(e)}</div>`).join('')}
                            </div>
                        </div>` : ''}
                        ${(iter.runtime_errors && iter.runtime_errors.length) ? `
                        <div class="detail-section">
                            <h4>Runtime Errors</h4>
                            <div class="error-list">
                                ${iter.runtime_errors.slice(0, 5).map(e => `<div class="error-item">${escapeHtml(e)}</div>`).join('')}
                            </div>
                        </div>` : ''}
                        <div class="detail-section">
                            <button class="secondary small" onclick="copyIterationCode(${i})">Copy Code</button>
                        </div>
                    </div>
                </div>
            `).join('');

            // Load iframes with blob URLs and inject runtime APIs
            const runtimeScript = `<script>
// AppGen Runtime APIs
const __appgenState = {};
const __baseUrl = '${window.location.origin}';

window.getState = async function(key) {
    const stored = localStorage.getItem('appgen_' + key);
    return stored ? JSON.parse(stored) : __appgenState[key] || null;
};

window.saveState = async function(key, value) {
    __appgenState[key] = value;
    localStorage.setItem('appgen_' + key, JSON.stringify(value));
};

window.textGen = async function(options) {
    try {
        const response = await fetch(__baseUrl + '/api/runtime/textgen', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(options)
        });
        const data = await response.json();
        return data.text;
    } catch (e) {
        console.error('textGen error:', e);
        return 'Error: ' + e.message;
    }
};

window.imageGen = async function(options) {
    try {
        const response = await fetch(__baseUrl + '/api/runtime/imagegen', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(options)
        });
        const data = await response.json();
        return data.url;
    } catch (e) {
        console.error('imageGen error:', e);
        return 'https://placehold.co/512x512/333/fff?text=Error';
    }
};
console.log('[AppGen] Runtime APIs loaded');
<\/script>`;

            iterationData.forEach((iter, i) => {
                const iframe = document.getElementById('iter-frame-' + i);
                if (iframe && iter.code) {
                    let code = iter.code;
                    // Inject runtime script
                    if (code.toLowerCase().includes('<head>')) {
                        code = code.replace(/<head>/i, '<head>' + runtimeScript);
                    } else {
                        code = runtimeScript + code;
                    }
                    const blob = new Blob([code], { type: 'text/html' });
                    iframe.src = URL.createObjectURL(blob);
                }
            });
        }

        function showIteration(index) {
            document.querySelectorAll('.iteration-tab').forEach((t, i) => t.classList.toggle('active', i === index));
            document.querySelectorAll('.iteration-content').forEach((c, i) => c.classList.toggle('active', i === index));
        }

        async function copyIterationCode(index) {
            const code = iterationData[index]?.code || '';
            try {
                await navigator.clipboard.writeText(code);
                alert('Code copied to clipboard!');
            } catch (e) {
                alert('Failed to copy: ' + e.message);
            }
        }

        async function loadApps() {
            const grid = document.getElementById('appsGrid');
            try {
                const res = await fetch('/api/apps', { headers: { 'Authorization': 'Bearer ' + token } });
                const data = await res.json();
                if (!data || data.length === 0) {
                    grid.innerHTML = '<div class="empty-state">No apps yet. Create your first app above!</div>';
                    return;
                }
                grid.innerHTML = data.map(app => `
                    <div class="app-card" onclick="viewApp('${app.id}')">
                        <div class="app-preview">
                            <iframe src="/app/${app.id}" sandbox="allow-scripts"></iframe>
                        </div>
                        <div class="app-info">
                            <div class="app-prompt">${escapeHtml(app.prompt)}</div>
                            <div class="app-meta">
                                <span>${app.iterations || 1} iter</span>
                                <span class="app-score">${app.score ? app.score.toFixed(1) : 'N/A'}</span>
                            </div>
                        </div>
                    </div>
                `).join('');
            } catch (e) {
                grid.innerHTML = '<div class="empty-state">Error: ' + e.message + '</div>';
            }
        }

        let currentAppId = null;

        async function viewApp(appId) {
            currentAppId = appId;
            try {
                const res = await fetch('/api/generate/' + appId, { headers: { 'Authorization': 'Bearer ' + token } });
                const data = await res.json();

                // Set title to truncated prompt
                const title = data.prompt?.substring(0, 40) || 'App';
                document.getElementById('modalTitle').textContent = title + (data.prompt?.length > 40 ? '...' : '');

                // Load app in portrait iframe - uses /app/{id} which has model APIs injected
                document.getElementById('modalBody').innerHTML = '<iframe src="/app/' + appId + '"></iframe>';

                // Set up button handlers
                document.getElementById('modalCopyBtn').onclick = () => copyAppCode(appId);
                document.getElementById('modalDeleteBtn').onclick = () => deleteApp(appId);

                document.getElementById('appModal').classList.add('active');
            } catch (e) {
                alert('Error loading app: ' + e.message);
            }
        }

        async function copyAppCode(appId) {
            try {
                const res = await fetch('/api/generate/' + appId, { headers: { 'Authorization': 'Bearer ' + token } });
                const data = await res.json();
                await navigator.clipboard.writeText(data.code || '');
                alert('Code copied to clipboard!');
            } catch (e) {
                alert('Error: ' + e.message);
            }
        }

        async function deleteApp(appId) {
            if (!confirm('Delete this app? This cannot be undone.')) return;
            try {
                const res = await fetch('/api/apps/' + appId, {
                    method: 'DELETE',
                    headers: { 'Authorization': 'Bearer ' + token }
                });
                if (!res.ok) {
                    const data = await res.json();
                    throw new Error(data.detail || 'Delete failed');
                }
                closeModal();
                loadApps();
            } catch (e) {
                alert('Error: ' + e.message);
            }
        }

        function closeModal() {
            document.getElementById('appModal').classList.remove('active');
        }

        function escapeHtml(text) {
            if (!text) return '';
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
    </script>
</body>
</html>
"""


@app.get("/app/{generation_id}", response_class=HTMLResponse)
async def serve_app(generation_id: str):
    """Serve a generated app with runtime APIs injected."""
    gen = get_generation(generation_id)

    if not gen or not gen.code:
        raise HTTPException(status_code=404, detail="App not found")

    # Runtime API injection script
    runtime_script = """
<script>
// AppGen Runtime APIs
const __appgenState = {};

window.getState = async function(key) {
    console.log('[API] getState:', key);
    await new Promise(r => setTimeout(r, 50));
    const stored = localStorage.getItem('appgen_' + key);
    return stored ? JSON.parse(stored) : __appgenState[key] || null;
};

window.saveState = async function(key, value) {
    console.log('[API] saveState:', key, value);
    await new Promise(r => setTimeout(r, 50));
    __appgenState[key] = value;
    localStorage.setItem('appgen_' + key, JSON.stringify(value));
};

window.textGen = async function(options) {
    console.log('[API] textGen:', options);
    try {
        const response = await fetch('/api/runtime/textgen', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(options)
        });
        const data = await response.json();
        return data.text;
    } catch (e) {
        console.error('textGen error:', e);
        return 'Generated response for: ' + (options.prompt || '').substring(0, 50);
    }
};

window.imageGen = async function(options) {
    console.log('[API] imageGen:', options);
    try {
        const response = await fetch('/api/runtime/imagegen', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(options)
        });
        const data = await response.json();
        return data.url;
    } catch (e) {
        console.error('imageGen error:', e);
        const size = options.size || '512x512';
        const [w, h] = size.split('x');
        return `https://placehold.co/${w}x${h}/333/fff?text=Image`;
    }
};

console.log('[AppGen] Runtime APIs injected');
</script>
"""

    # Inject runtime script
    code = gen.code
    if "<head>" in code.lower():
        code = code.replace("<head>", "<head>" + runtime_script, 1)
        code = code.replace("<HEAD>", "<HEAD>" + runtime_script, 1)
    else:
        code = runtime_script + code

    return HTMLResponse(content=code)


# Runtime API proxies for generated apps
@app.post("/api/runtime/textgen")
async def runtime_textgen(request: dict):
    """Proxy for textGen calls from generated apps."""
    import litellm

    config = get_config()
    prompt = request.get("prompt", "")
    system_prompt = request.get("systemPrompt", "")
    max_tokens = request.get("maxTokens", 500)

    try:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = await litellm.acompletion(
            model=config.models.fast,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.7,
        )

        return {"text": response.choices[0].message.content}
    except Exception as e:
        logger.error(f"textGen error: {e}")
        return {"text": f"Generated response for: {prompt[:50]}"}


@app.post("/api/runtime/imagegen")
async def runtime_imagegen(request: dict):
    """Proxy for imageGen calls from generated apps using Imagen 4.0."""
    import os

    config = get_config()
    prompt = request.get("prompt", "image")
    size = request.get("size", "512x512")

    try:
        # Use Google GenAI SDK for Imagen 4.0
        from google import genai

        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY or GOOGLE_API_KEY not set")

        client = genai.Client(api_key=api_key)
        response = client.models.generate_images(
            model=config.models.image_gen,
            prompt=prompt,
            config={"number_of_images": 1}
        )

        if response.generated_images and len(response.generated_images) > 0:
            img_bytes = response.generated_images[0].image.image_bytes
            import base64
            b64_data = base64.b64encode(img_bytes).decode('utf-8')
            return {"url": f"data:image/png;base64,{b64_data}"}

        # Fallback to placeholder
        w, h = size.split("x")
        return {"url": f"https://placehold.co/{w}x{h}/333/fff?text={prompt[:20]}"}

    except Exception as e:
        logger.error(f"imageGen error: {e}")
        w, h = size.split("x")
        return {"url": f"https://placehold.co/{w}x{h}/333/fff?text={prompt[:20]}"}


# Health check
@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}
