/**
 * Smart Transit - Taiwan Railway & THSR Route Finder
 * Frontend Application
 */

// ==================== Configuration ====================
const API_BASE = window.location.origin;
const SOCKET_IO_URL = API_BASE;

// ==================== State Management ====================
const state = {
    stations: [],
    currentSearch: null,
    routes: [],
    selectedMode: 'balanced',
    socket: null,
    activeInput: null
};

// ==================== DOM Elements ====================
const elements = {
    originInput: document.getElementById('origin-input'),
    destinationInput: document.getElementById('destination-input'),
    swapBtn: document.getElementById('swap-btn'),
    dateInput: document.getElementById('date-input'),
    timeInput: document.getElementById('time-input'),
    timeType: document.getElementById('time-type'),
    passengerType: document.getElementById('passenger-type'),
    searchBtn: document.getElementById('search-btn'),
    filterSection: document.getElementById('filter-section'),
    filterTabs: document.querySelectorAll('.filter-tab'),
    delayBar: document.getElementById('delay-bar'),
    delayList: document.getElementById('delay-list'),
    resultsSection: document.getElementById('results-section'),
    loadingSection: document.getElementById('loading-section'),
    errorSection: document.getElementById('error-section'),
    errorMessage: document.getElementById('error-message'),
    retryBtn: document.getElementById('retry-btn'),
    autocompleteDropdown: document.getElementById('autocomplete-dropdown'),
    toastContainer: document.getElementById('toast-container'),
    traDelay: document.getElementById('tra-delay'),
    thsrDelay: document.getElementById('thsr-delay')
};

// ==================== Initialization ====================
document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});

async function initializeApp() {
    // Set default date/time
    setDefaultDateTime();
    
    // Load stations
    await loadStations();
    
    // Setup event listeners
    setupEventListeners();
    
    // Connect WebSocket
    connectWebSocket();
    
    // Fetch initial delay info
    fetchDelayInfo();
}

function setDefaultDateTime() {
    const now = new Date();
    elements.dateInput.value = now.toISOString().split('T')[0];
    elements.timeInput.value = now.toTimeString().slice(0, 5);
}

// ==================== Event Listeners ====================
function setupEventListeners() {
    // Search
    elements.searchBtn.addEventListener('click', performSearch);
    
    // Swap
    elements.swapBtn.addEventListener('click', swapLocations);
    
    // Filter tabs
    elements.filterTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            selectFilterMode(tab.dataset.mode);
        });
    });
    
    // Retry
    elements.retryBtn.addEventListener('click', performSearch);
    
    // Autocomplete
    elements.originInput.addEventListener('input', (e) => handleAutocomplete(e, 'origin'));
    elements.destinationInput.addEventListener('input', (e) => handleAutocomplete(e, 'destination'));
    elements.originInput.addEventListener('focus', () => {
        state.activeInput = 'origin';
        showAutocomplete(elements.originInput.value, 'origin');
    });
    elements.destinationInput.addEventListener('focus', () => {
        state.activeInput = 'destination';
        showAutocomplete(elements.destinationInput.value, 'destination');
    });
    
    // Close autocomplete on outside click
    document.addEventListener('click', (e) => {
        if (!e.target.closest('.input-group') && !e.target.closest('.autocomplete-dropdown')) {
            hideAutocomplete();
        }
    });
    
    // Keyboard navigation
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && elements.autocompleteDropdown.classList.contains('visible')) {
            const selected = elements.autocompleteDropdown.querySelector('.autocomplete-item.selected');
            if (selected) {
                selectAutocompleteItem(selected);
            } else {
                performSearch();
            }
        }
    });
}

// ==================== API Calls ====================
async function loadStations() {
    try {
        const response = await fetch(`${API_BASE}/api/stations`);
        const data = await response.json();
        state.stations = data.stations || [];
    } catch (error) {
        console.error('Failed to load stations:', error);
        showToast('無法載入站點資料', 'error');
    }
}

async function performSearch() {
    const origin = elements.originInput.value.trim();
    const destination = elements.destinationInput.value.trim();
    
    if (!origin || !destination) {
        showToast('請輸入出發地和目的地', 'warning');
        return;
    }
    
    // Show loading
    showLoading();
    
    const searchParams = {
        origin: origin,
        destination: destination,
        datetime: `${elements.dateInput.value}T${elements.timeInput.value}:00`,
        depart_or_arrive: elements.timeType.value,
        passenger_type: elements.passengerType.value,
        mode: state.selectedMode
    };
    
    try {
        const response = await fetch(`${API_BASE}/api/search`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(searchParams)
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || '搜尋失敗');
        }
        
        const data = await response.json();
        state.currentSearch = data;
        state.routes = data.routes || [];
        
        showResults();
    } catch (error) {
        showError(error.message);
    }
}

async function fetchDelayInfo() {
    try {
        const response = await fetch(`${API_BASE}/api/delays`);
        const data = await response.json();
        
        // Update header status
        if (data.status) {
            const traStatus = data.status.tra;
            const thsrStatus = data.status.thsr;
            
            if (traStatus) {
                elements.traDelay.textContent = traStatus.delayed_count > 0 
                    ? `${traStatus.delayed_count}班` 
                    : '正常';
                if (traStatus.status === 'warning') {
                    document.querySelector('#tra-status .status-dot').classList.add('delayed');
                }
            }
            
            if (thsrStatus) {
                elements.thsrDelay.textContent = thsrStatus.delayed_count > 0 
                    ? `${thsrStatus.delayed_count}班` 
                    : '正常';
                if (thsrStatus.status === 'warning') {
                    document.querySelector('#thsr-status .status-dot').classList.add('delayed');
                }
            }
        }
        
        // Update delay bar
        updateDelayBar(data.delays);
    } catch (error) {
        console.error('Failed to fetch delays:', error);
    }
}

// ==================== UI Updates ====================
function showLoading() {
    elements.resultsSection.style.display = 'none';
    elements.errorSection.style.display = 'none';
    elements.loadingSection.style.display = 'flex';
}

function showError(message) {
    elements.loadingSection.style.display = 'none';
    elements.resultsSection.style.display = 'none';
    elements.errorSection.style.display = 'flex';
    elements.errorMessage.textContent = message;
}

function showResults() {
    elements.loadingSection.style.display = 'none';
    elements.errorSection.style.display = 'none';
    elements.resultsSection.style.display = 'flex';
    elements.filterSection.style.display = 'block';
    
    renderRoutes();
}

function renderRoutes() {
    if (state.routes.length === 0) {
        elements.resultsSection.innerHTML = `
            <div class="results-placeholder">
                <div class="placeholder-icon">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                        <circle cx="12" cy="12" r="10"/>
                        <path d="M8 12h8M12 8v8"/>
                    </svg>
                </div>
                <p>找不到符合的路線</p>
                <p class="placeholder-hint">嘗試其他時間或站點</p>
            </div>
        `;
        return;
    }
    
    const routesHTML = state.routes.map((route, index) => createRouteCard(route, index)).join('');
    elements.resultsSection.innerHTML = routesHTML;
    
    // Add click handlers for expansion
    document.querySelectorAll('.route-card-header').forEach(header => {
        header.addEventListener('click', () => {
            const card = header.closest('.route-card');
            card.classList.toggle('expanded');
        });
    });
}

function createRouteCard(route, index) {
    const modeLabels = {
        economy: '💰 經濟',
        balanced: '⚖️ 平衡',
        express: '⚡ 極速',
        fewer_transfers: '🔄 少轉乘'
    };
    
    const modeLabelsEn = {
        economy: 'Economy',
        balanced: 'Balanced',
        express: 'Express',
        fewer_transfers: 'Fewer Transfers'
    };
    
    const segmentsHTML = route.segments.map(segment => createSegmentHTML(segment)).join('');
    
    return `
        <article class="route-card ${index === 0 ? 'best' : ''}" data-route-id="${route.id}">
            <div class="route-card-header">
                <div class="route-summary">
                    <div class="route-stat">
                        <span class="stat-label">總時間</span>
                        <span class="stat-value time">${formatDuration(route.total_time)}</span>
                    </div>
                    <div class="route-stat">
                        <span class="stat-label">總票價</span>
                        <span class="stat-value price">$${route.total_price}</span>
                    </div>
                    <div class="route-stat">
                        <span class="stat-label">轉乘</span>
                        <span class="stat-value">${route.transfer_count}次</span>
                    </div>
                </div>
                <div class="route-score">
                    <span class="score-badge">CP值 ${route.score}</span>
                    <span class="route-badge">${modeLabelsEn[route.mode] || route.mode}</span>
                </div>
            </div>
            <div class="route-card-body">
                <div class="route-segments">
                    ${segmentsHTML}
                </div>
            </div>
        </article>
    `;
}

function createSegmentHTML(segment) {
    const trainBadgeClass = segment.train_type.includes('THSR') ? 'thsr' : 'tra';
    const trainTypeName = getTrainTypeName(segment.train_type);
    const delayClass = segment.delay_minutes > 10 ? 'major' : 
                       segment.delay_minutes > 3 ? 'moderate' : 
                       segment.delay_minutes > 0 ? 'minor' : '';
    
    const delayHTML = segment.delay_minutes > 0 
        ? `<span class="delay-indicator ${delayClass}">延誤 ${segment.delay_minutes}分</span>` 
        : '';
    
    return `
        <div class="segment">
            <div class="segment-line">
                <div class="segment-node start"></div>
                <div class="segment-node end"></div>
            </div>
            <div class="segment-content">
                <div class="segment-header">
                    <span class="train-badge ${trainBadgeClass}">
                        ${trainTypeName} ${segment.train_number}
                    </span>
                    <span class="segment-time">
                        ${segment.departure_time} → ${segment.arrival_time}
                    </span>
                    ${delayHTML}
                </div>
                <div class="segment-stations">
                    <div class="station-row from">
                        <span class="station-dot"></span>
                        <span class="station-name">${getStationName(segment.from_station)}</span>
                    </div>
                    <div class="station-row to">
                        <span class="station-dot"></span>
                        <span class="station-name">${getStationName(segment.to_station)}</span>
                        <span class="segment-duration">${segment.duration_minutes}分</span>
                        <span class="segment-price">$${segment.price}</span>
                    </div>
                </div>
            </div>
        </div>
    `;
}

function updateDelayBar(delays) {
    if (!delays || Object.keys(delays).length === 0) {
        elements.delayBar.style.display = 'none';
        return;
    }
    
    elements.delayBar.style.display = 'block';
    
    const delayItems = Object.entries(delays)
        .filter(([_, minutes]) => minutes > 0)
        .slice(0, 5)
        .map(([train, minutes]) => {
            const severity = minutes > 10 ? 'severe' : '';
            return `
                <div class="alert-item">
                    <span class="alert-train">${train}</span>
                    <span class="alert-delay ${severity}">延誤 ${minutes} 分</span>
                </div>
            `;
        }).join('');
    
    elements.delayList.innerHTML = delayItems || '<p style="color: var(--success);">目前無延誤資訊</p>';
}

// ==================== Autocomplete ====================
function handleAutocomplete(event, type) {
    const value = event.target.value;
    showAutocomplete(value, type);
}

function showAutocomplete(query, type) {
    if (!query || query.length < 1) {
        hideAutocomplete();
        return;
    }
    
    const matches = state.stations.filter(station => {
        const name = station.name_zh.toLowerCase();
        const enName = (station.name_en || '').toLowerCase();
        const q = query.toLowerCase();
        return name.includes(q) || enName.includes(q) || name.startsWith(q);
    }).slice(0, 8);
    
    if (matches.length === 0) {
        hideAutocomplete();
        return;
    }
    
    const itemsHTML = matches.map((station, index) => `
        <div class="autocomplete-item ${station.type?.[0]?.toLowerCase().includes('thsr') ? 'thsr' : 'tra'}" 
             data-name="${station.name_zh}" 
             data-type="${station.type?.[0] || 'TRA'}">
            <svg class="autocomplete-item-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="3"/>
                <path d="M12 2v4m0 12v4M2 12h4m12 0h4"/>
            </svg>
            <span class="autocomplete-item-name">${station.name_zh}</span>
            <span class="autocomplete-item-type">${station.type?.join(', ') || 'TRA'}</span>
        </div>
    `).join('');
    
    elements.autocompleteDropdown.innerHTML = itemsHTML;
    elements.autocompleteDropdown.classList.add('visible');
    
    // Position dropdown
    const input = type === 'origin' ? elements.originInput : elements.destinationInput;
    const rect = input.getBoundingClientRect();
    elements.autocompleteDropdown.style.top = `${rect.bottom + 8}px`;
    elements.autocompleteDropdown.style.left = `${rect.left}px`;
    elements.autocompleteDropdown.style.width = `${rect.width}px`;
    
    // Add click handlers
    elements.autocompleteDropdown.querySelectorAll('.autocomplete-item').forEach(item => {
        item.addEventListener('click', () => selectAutocompleteItem(item));
        item.addEventListener('mouseenter', () => {
            elements.autocompleteDropdown.querySelectorAll('.autocomplete-item').forEach(i => i.classList.remove('selected'));
            item.classList.add('selected');
        });
    });
}

function selectAutocompleteItem(item) {
    const name = item.dataset.name;
    
    if (state.activeInput === 'origin') {
        elements.originInput.value = name;
    } else {
        elements.destinationInput.value = name;
    }
    
    hideAutocomplete();
}

function hideAutocomplete() {
    elements.autocompleteDropdown.classList.remove('visible');
}

// ==================== Filter Mode ====================
function selectFilterMode(mode) {
    state.selectedMode = mode;
    
    elements.filterTabs.forEach(tab => {
        tab.classList.toggle('active', tab.dataset.mode === mode);
    });
    
    // Re-render with new mode
    if (state.routes.length > 0) {
        // Resort routes based on mode
        const modeSortOrders = {
            economy: 'price',
            balanced: 'score',
            express: 'time',
            fewer_transfers: 'transfers'
        };
        
        const sortKey = modeSortOrders[mode] || 'score';
        state.routes.sort((a, b) => {
            if (sortKey === 'price') return a.total_price - b.total_price;
            if (sortKey === 'time') return a.total_time - b.total_time;
            if (sortKey === 'transfers') return a.transfer_count - b.transfer_count;
            return b.score - a.score;
        });
        
        renderRoutes();
    }
}

// ==================== Utilities ====================
function swapLocations() {
    const temp = elements.originInput.value;
    elements.originInput.value = elements.destinationInput.value;
    elements.destinationInput.value = temp;
    
    // Add animation
    elements.swapBtn.style.transform = 'rotate(180deg)';
    setTimeout(() => {
        elements.swapBtn.style.transform = '';
    }, 300);
}

function formatDuration(minutes) {
    if (minutes < 60) {
        return `${minutes}分`;
    }
    const hours = Math.floor(minutes / 60);
    const mins = minutes % 60;
    return mins > 0 ? `${hours}時${mins}分` : `${hours}時`;
}

function getTrainTypeName(type) {
    const typeMap = {
        'THSR': '高鐵',
        'TRA_LOCAL': '區間車',
        'TRA_FAST': '區間快車',
        'TRA_EXPRESS': '自強/莒光',
        'TRA_PARKING': '區間快'
    };
    return typeMap[type] || '列車';
}

function getStationName(stationId) {
    const station = state.stations.find(s => s.id === stationId);
    return station ? station.name_zh : stationId;
}

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    const icons = {
        warning: '<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="var(--warning)" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
        error: '<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="var(--danger)" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
        success: '<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="var(--success)" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>'
    };
    
    toast.innerHTML = `${icons[type] || ''}<span class="toast-message">${message}</span>`;
    elements.toastContainer.appendChild(toast);
    
    // Auto remove
    setTimeout(() => {
        toast.classList.add('fade-out');
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// ==================== WebSocket ====================
function connectWebSocket() {
    try {
        state.socket = io(SOCKET_IO_URL, {
            transports: ['websocket', 'polling']
        });
        
        state.socket.on('connect', () => {
            console.log('WebSocket connected');
            state.socket.emit('subscribe_delays', { lines: ['TRA', 'THSR'] });
        });
        
        state.socket.on('delay_update', (data) => {
            console.log('Delay update:', data);
            updateDelayBar(data.alerts || {});
            showToast(`延遜資訊更新：${data.count || 0} 班列車`, 'warning');
        });
        
        state.socket.on('route_update', (data) => {
            console.log('Route update:', data);
            showToast('路線已更新', 'success');
            // Refresh routes if needed
            if (state.currentSearch && data.search_id === state.currentSearch.search_id) {
                // Update specific route
            }
        });
        
        state.socket.on('reroute_needed', (data) => {
            console.log('Reroute needed:', data);
            showToast(data.message, 'warning');
        });
        
        state.socket.on('disconnect', () => {
            console.log('WebSocket disconnected');
        });
        
    } catch (error) {
        console.error('WebSocket connection failed:', error);
    }
}

// ==================== Refresh Functions ====================
setInterval(fetchDelayInfo, 60000); // Refresh delays every minute

// Export for debugging
window.smartTransit = {
    state,
    search: performSearch,
    refreshDelays: fetchDelayInfo
};
