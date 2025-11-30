/**
 * jsdom-based Runtime Executor
 *
 * Simulates a WebKit environment with:
 * - Mocked getState/saveState/textGen/imageGen with call tracking
 * - Runtime error and console log capture
 * - Basic user interaction simulation
 * - DOM element verification
 *
 * Usage: node jsdom_runner.js <html_file> [tests_file]
 * Output: JSON to stdout
 */

const { JSDOM } = require('jsdom');
const fs = require('fs');
const path = require('path');

// Real API support using @google/genai SDK
const USE_REAL_API = process.env.USE_REAL_API === '1';
const GEMINI_API_KEY = process.env.GEMINI_API_KEY;
let genAI = null;

if (USE_REAL_API && GEMINI_API_KEY) {
    const { GoogleGenAI } = require('@google/genai');
    genAI = new GoogleGenAI({ apiKey: GEMINI_API_KEY });
    console.error('[jsdom_runner] Using REAL API: gemini-3-pro-preview (text), imagen-3.0-generate-002 (image)');
}

// Runtime tracking
const runtimeState = {
    apiCalls: [],
    stateStore: {},
    errors: [],
    consoleLogs: [],
    domSnapshot: null,
    testResults: []
};

/**
 * Create mocked runtime APIs with call tracking
 */
function createMockedAPIs() {
    return {
        // Mocked getState - returns from in-memory store
        getState: async function(key) {
            runtimeState.apiCalls.push({
                api: 'getState',
                args: { key },
                timestamp: Date.now()
            });
            return runtimeState.stateStore[key] || null;
        },

        // Mocked saveState - saves to in-memory store
        saveState: async function(key, value) {
            runtimeState.apiCalls.push({
                api: 'saveState',
                args: { key, value },
                timestamp: Date.now()
            });
            runtimeState.stateStore[key] = value;
            return true;
        },

        // textGen - uses real API if USE_REAL_API=1, otherwise mock
        textGen: async function(options) {
            runtimeState.apiCalls.push({
                api: 'textGen',
                args: options,
                timestamp: Date.now()
            });

            // Use real Gemini API if enabled
            if (USE_REAL_API && genAI) {
                try {
                    const prompt = options.prompt || '';
                    const systemPrompt = options.systemPrompt || '';
                    const maxTokens = options.maxTokens || 500;

                    const fullPrompt = systemPrompt ? `${systemPrompt}\n\n${prompt}` : prompt;
                    const response = await genAI.models.generateContent({
                        model: 'gemini-3-pro-preview',
                        contents: fullPrompt,
                        config: { maxOutputTokens: maxTokens }
                    });

                    const text = response.text || '';
                    if (!text) {
                        throw new Error('Empty response from API');
                    }
                    runtimeState.consoleLogs.push({
                        level: 'info',
                        message: `[REAL API] textGen returned ${text.length} chars`,
                        timestamp: Date.now()
                    });
                    return text;
                } catch (e) {
                    runtimeState.errors.push({
                        type: 'api_error',
                        message: `textGen API error: ${e.message}`,
                        timestamp: Date.now()
                    });
                    throw e;
                }
            }

            // Mock response based on prompt
            const prompt = options.prompt || '';
            if (prompt.toLowerCase().includes('riddle')) {
                return "What has keys but no locks? A keyboard!";
            }
            if (prompt.toLowerCase().includes('title')) {
                return "Generated Title";
            }
            if (prompt.toLowerCase().includes('mood') || prompt.toLowerCase().includes('emotion')) {
                return "Your mood appears positive today.";
            }
            if (prompt.toLowerCase().includes('wish') || prompt.toLowerCase().includes('goal')) {
                return "Break it into smaller steps and start with the first one.";
            }
            return "Mock generated text response for: " + prompt.substring(0, 50);
        },

        // imageGen - uses real API if USE_REAL_API=1, otherwise mock
        imageGen: async function(options) {
            runtimeState.apiCalls.push({
                api: 'imageGen',
                args: options,
                timestamp: Date.now()
            });

            // Use real Imagen API if enabled
            if (USE_REAL_API && genAI) {
                try {
                    const prompt = options.prompt || 'A colorful abstract image';
                    const response = await genAI.models.generateImages({
                        model: 'imagen-4.0-generate-001',
                        prompt: prompt,
                        config: { numberOfImages: 1 }
                    });

                    if (response.generatedImages && response.generatedImages.length > 0) {
                        const imgBytes = response.generatedImages[0].image.imageBytes;
                        const dataUrl = `data:image/png;base64,${imgBytes}`;
                        runtimeState.consoleLogs.push({
                            level: 'info',
                            message: `[REAL API] imageGen returned image (${imgBytes.length} bytes base64)`,
                            timestamp: Date.now()
                        });
                        return dataUrl;
                    }
                    throw new Error('No image generated');
                } catch (e) {
                    runtimeState.errors.push({
                        type: 'api_error',
                        message: `imageGen API error: ${e.message}`,
                        timestamp: Date.now()
                    });
                    // Fall back to mock on error
                    runtimeState.consoleLogs.push({
                        level: 'warn',
                        message: `[REAL API] imageGen failed, using mock: ${e.message}`,
                        timestamp: Date.now()
                    });
                }
            }

            // Return a data URL for a simple colored rectangle (mock)
            return "data:image/svg+xml;base64," + Buffer.from(
                `<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512">
                    <rect width="100%" height="100%" fill="#${Math.floor(Math.random()*16777215).toString(16).padStart(6,'0')}"/>
                    <text x="50%" y="50%" text-anchor="middle" fill="white" font-size="20">Mock Image</text>
                </svg>`
            ).toString('base64');
        }
    };
}

/**
 * Create virtual console that captures logs
 */
function createVirtualConsole() {
    const virtualConsole = new (require('jsdom').VirtualConsole)();

    virtualConsole.on('log', (...args) => {
        runtimeState.consoleLogs.push({ level: 'log', message: args.join(' '), timestamp: Date.now() });
    });
    virtualConsole.on('info', (...args) => {
        runtimeState.consoleLogs.push({ level: 'info', message: args.join(' '), timestamp: Date.now() });
    });
    virtualConsole.on('warn', (...args) => {
        runtimeState.consoleLogs.push({ level: 'warn', message: args.join(' '), timestamp: Date.now() });
    });
    virtualConsole.on('error', (...args) => {
        runtimeState.consoleLogs.push({ level: 'error', message: args.join(' '), timestamp: Date.now() });
        runtimeState.errors.push({ type: 'console.error', message: args.join(' '), timestamp: Date.now() });
    });
    virtualConsole.on('jsdomError', (error) => {
        runtimeState.errors.push({ type: 'jsdomError', message: error.message, stack: error.stack, timestamp: Date.now() });
    });

    return virtualConsole;
}

/**
 * Capture DOM snapshot for verification
 */
function captureDOMSnapshot(document) {
    const snapshot = {
        title: document.title || '',
        elements: {},
        interactiveElements: [],
        textContent: ''
    };

    // Count key element types
    const elementTypes = ['div', 'button', 'input', 'form', 'canvas', 'img', 'span', 'p', 'h1', 'h2', 'h3'];
    elementTypes.forEach(tag => {
        const count = document.querySelectorAll(tag).length;
        if (count > 0) {
            snapshot.elements[tag] = count;
        }
    });

    // Find interactive elements
    document.querySelectorAll('button, input, [onclick], [touchstart]').forEach(el => {
        snapshot.interactiveElements.push({
            tag: el.tagName.toLowerCase(),
            id: el.id || null,
            class: el.className || null,
            text: el.textContent?.trim().substring(0, 50) || null
        });
    });

    // Get visible text content (truncated)
    snapshot.textContent = document.body?.textContent?.replace(/\s+/g, ' ').trim().substring(0, 500) || '';

    return snapshot;
}

/**
 * Simulate user interaction
 */
function simulateInteraction(document, selector, eventType = 'click') {
    const element = document.querySelector(selector);
    if (!element) {
        return { success: false, error: `Element not found: ${selector}` };
    }

    try {
        const event = new document.defaultView.Event(eventType, { bubbles: true, cancelable: true });
        element.dispatchEvent(event);
        return { success: true, element: element.tagName };
    } catch (e) {
        return { success: false, error: e.message };
    }
}

/**
 * Run generated tests if provided
 */
async function runTests(window, testsJson) {
    if (!testsJson || !testsJson.tests) return [];

    const results = [];

    for (const test of testsJson.tests) {
        try {
            // Create async function from test code
            // Inject API bindings so tests can call getState/saveState directly without window prefix
            const testFn = new Function('document', 'window', `
                return (async () => {
                    // Expose runtime APIs in local scope for tests
                    const getState = window.getState;
                    const saveState = window.saveState;
                    const textGen = window.textGen;
                    const imageGen = window.imageGen;
                    // Expose els object if defined by generated code
                    const els = window.els || {};
                    // Expose DOM types for instanceof checks
                    const Element = window.Element;
                    const HTMLElement = window.HTMLElement;
                    const Node = window.Node;

                    ${test.code}
                    // Try to call the test function if it was defined
                    if (typeof ${test.journey_id ? `test_${test.journey_id}` : 'runTest'} === 'function') {
                        return await ${test.journey_id ? `test_${test.journey_id}` : 'runTest'}();
                    }
                    return { passed: true, details: 'Test code executed without errors' };
                })();
            `);

            const result = await Promise.race([
                testFn(window.document, window),
                new Promise((_, reject) => setTimeout(() => reject(new Error('Test timeout')), 5000))
            ]);

            results.push({
                name: test.name,
                journey_id: test.journey_id,
                passed: result?.passed ?? true,
                details: result?.details ?? 'Completed',
                error: null
            });
        } catch (e) {
            results.push({
                name: test.name,
                journey_id: test.journey_id,
                passed: false,
                details: null,
                error: e.message
            });
        }
    }

    return results;
}

/**
 * Main execution function
 */
async function executeRuntime(htmlPath, testsPath) {
    // Read HTML file
    const htmlContent = fs.readFileSync(htmlPath, 'utf-8');

    // Read tests if provided
    let testsJson = null;
    if (testsPath && fs.existsSync(testsPath)) {
        try {
            testsJson = JSON.parse(fs.readFileSync(testsPath, 'utf-8'));
        } catch (e) {
            runtimeState.errors.push({ type: 'test_load', message: `Failed to load tests: ${e.message}` });
        }
    }

    // Create JSDOM instance with mocked APIs
    const dom = new JSDOM(htmlContent, {
        runScripts: 'dangerously',
        resources: 'usable',
        virtualConsole: createVirtualConsole(),
        beforeParse(window) {
            // Inject mocked APIs into global scope
            const apis = createMockedAPIs();
            window.getState = apis.getState;
            window.saveState = apis.saveState;
            window.textGen = apis.textGen;
            window.imageGen = apis.imageGen;

            // Polyfill requestAnimationFrame/cancelAnimationFrame (not in jsdom)
            let rafId = 0;
            const rafCallbacks = new Map();
            window.requestAnimationFrame = function(callback) {
                const id = ++rafId;
                const timeoutId = setTimeout(() => {
                    rafCallbacks.delete(id);
                    callback(Date.now());
                }, 16); // ~60fps
                rafCallbacks.set(id, timeoutId);
                return id;
            };
            window.cancelAnimationFrame = function(id) {
                const timeoutId = rafCallbacks.get(id);
                if (timeoutId) {
                    clearTimeout(timeoutId);
                    rafCallbacks.delete(id);
                }
            };

            // Polyfill AudioContext (not in jsdom)
            class MockAudioContext {
                constructor() {
                    this.state = 'running';
                    this.currentTime = 0;
                    this.destination = {};
                    this.sampleRate = 44100;
                }
                createOscillator() {
                    return {
                        type: 'sine',
                        frequency: { value: 440, setValueAtTime: () => {} },
                        connect: () => {},
                        start: () => {},
                        stop: () => {},
                        disconnect: () => {}
                    };
                }
                createGain() {
                    return {
                        gain: { value: 1, setValueAtTime: () => {}, linearRampToValueAtTime: () => {} },
                        connect: () => {},
                        disconnect: () => {}
                    };
                }
                createBufferSource() {
                    return {
                        buffer: null,
                        connect: () => {},
                        start: () => {},
                        stop: () => {},
                        disconnect: () => {}
                    };
                }
                decodeAudioData(buffer) {
                    return Promise.resolve({ duration: 1, numberOfChannels: 2 });
                }
                resume() { return Promise.resolve(); }
                suspend() { return Promise.resolve(); }
                close() { return Promise.resolve(); }
            }
            window.AudioContext = MockAudioContext;
            window.webkitAudioContext = MockAudioContext;

            // Polyfill performance.now() if needed
            if (!window.performance) {
                window.performance = {};
            }
            if (!window.performance.now) {
                const startTime = Date.now();
                window.performance.now = function() {
                    return Date.now() - startTime;
                };
            }

            // Mock localStorage to track forbidden usage
            window.localStorage = new Proxy({}, {
                get: (target, prop) => {
                    runtimeState.errors.push({
                        type: 'forbidden_api',
                        message: `localStorage.${String(prop)} accessed`,
                        timestamp: Date.now()
                    });
                    return undefined;
                },
                set: (target, prop, value) => {
                    runtimeState.errors.push({
                        type: 'forbidden_api',
                        message: `localStorage.${String(prop)} = ${JSON.stringify(value)}`,
                        timestamp: Date.now()
                    });
                    return true;
                }
            });

            // Mock fetch to track forbidden usage
            window.fetch = async (...args) => {
                runtimeState.errors.push({
                    type: 'forbidden_api',
                    message: `fetch() called with: ${JSON.stringify(args[0])}`,
                    timestamp: Date.now()
                });
                throw new Error('fetch is not allowed');
            };

            // Track unhandled errors
            window.onerror = (message, source, lineno, colno, error) => {
                runtimeState.errors.push({
                    type: 'runtime_error',
                    message: message,
                    source: source,
                    line: lineno,
                    column: colno,
                    stack: error?.stack,
                    timestamp: Date.now()
                });
            };

            // Track unhandled promise rejections
            window.onunhandledrejection = (event) => {
                runtimeState.errors.push({
                    type: 'unhandled_rejection',
                    message: event.reason?.message || String(event.reason),
                    timestamp: Date.now()
                });
            };
        }
    });

    const window = dom.window;
    const document = window.document;

    // Wait for DOM to be ready and scripts to execute
    await new Promise(resolve => setTimeout(resolve, 500));

    // Capture DOM snapshot
    runtimeState.domSnapshot = captureDOMSnapshot(document);

    // Run tests if provided
    if (testsJson) {
        runtimeState.testResults = await runTests(window, testsJson);
    }

    // Try some basic interactions
    const interactionResults = [];

    // Try clicking start/play buttons
    ['button', '[id*="start"]', '[id*="play"]', '[class*="start"]', '[class*="play"]'].forEach(selector => {
        const result = simulateInteraction(document, selector);
        if (result.success) {
            interactionResults.push({ selector, ...result });
        }
    });

    // Wait for any async operations
    await new Promise(resolve => setTimeout(resolve, 300));

    // Final DOM snapshot after interactions
    const finalSnapshot = captureDOMSnapshot(document);

    // Clean up
    dom.window.close();

    // Build structured output
    const output = {
        passed: runtimeState.errors.filter(e => e.type !== 'forbidden_api' || e.message.includes('localStorage')).length === 0,
        htmlFile: path.basename(htmlPath),
        execution: {
            apiCalls: runtimeState.apiCalls,
            stateStore: runtimeState.stateStore,
            errors: runtimeState.errors,
            consoleLogs: runtimeState.consoleLogs
        },
        dom: {
            initial: runtimeState.domSnapshot,
            afterInteraction: finalSnapshot
        },
        interactions: interactionResults,
        tests: runtimeState.testResults,
        summary: {
            totalApiCalls: runtimeState.apiCalls.length,
            apiBreakdown: runtimeState.apiCalls.reduce((acc, call) => {
                acc[call.api] = (acc[call.api] || 0) + 1;
                return acc;
            }, {}),
            errorCount: runtimeState.errors.length,
            consoleLogCount: runtimeState.consoleLogs.length,
            interactiveElementCount: runtimeState.domSnapshot.interactiveElements.length,
            testsRun: runtimeState.testResults.length,
            testsPassed: runtimeState.testResults.filter(t => t.passed).length
        }
    };

    return output;
}

// Main entry point
async function main() {
    const args = process.argv.slice(2);

    if (args.length < 1) {
        console.error(JSON.stringify({ error: 'Usage: node jsdom_runner.js <html_file> [tests_file]' }));
        process.exit(1);
    }

    const htmlPath = args[0];
    const testsPath = args[1] || null;

    if (!fs.existsSync(htmlPath)) {
        console.error(JSON.stringify({ error: `HTML file not found: ${htmlPath}` }));
        process.exit(1);
    }

    try {
        const result = await executeRuntime(htmlPath, testsPath);
        console.log(JSON.stringify(result, null, 2));
    } catch (e) {
        console.error(JSON.stringify({
            error: e.message,
            stack: e.stack,
            passed: false
        }));
        process.exit(1);
    }
}

main();
