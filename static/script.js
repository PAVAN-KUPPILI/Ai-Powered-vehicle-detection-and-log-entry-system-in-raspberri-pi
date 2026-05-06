// ANPR Dashboard Controller

// State Management
const state = {
    currentPage: 1,
    rowsPerPage: 10,
    allDetections: [],
    filteredDetections: [],
    knownVehicles: [],
    editModeId: null
};

// Initialization
document.addEventListener('DOMContentLoaded', () => {
    initDashboard();
});

function initDashboard() {
    loadDetections();          // Fetch logs
    loadKnownVehicles();       // Fetch known vehicles
    loadStats();               // Fetch widgets stats

    // Auto-refresh stats every 10 seconds
    setInterval(loadStats, 10000);

    // [NEW] Setup Event Listeners
    setupEventListeners();
}

function setupEventListeners() {
    // 1. Search Filter
    const searchInput = document.getElementById('search-input'); // Verify ID in HTML
    if (searchInput) {
        searchInput.addEventListener('input', (e) => {
            const term = e.target.value.toLowerCase();
            state.filteredDetections = state.allDetections.filter(d =>
                d.license_plate.toLowerCase().includes(term) ||
                (d.vehicle_type && d.vehicle_type.toLowerCase().includes(term))
            );
            state.currentPage = 1; // Reset to first page
            renderTable();
        });
    }

    // 2. Pagination Controls
    const prevBtn = document.getElementById('prev-btn');
    const nextBtn = document.getElementById('next-btn');

    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            if (state.currentPage > 1) {
                state.currentPage--;
                renderTable();
            }
        });
    }

    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            const maxPage = Math.ceil(state.filteredDetections.length / state.rowsPerPage);
            if (state.currentPage < maxPage) {
                state.currentPage++;
                renderTable();
            }
        });
    }
}

// Navigation Logic
window.switchTab = function (tabName) {
    // 1. Hide all tabs
    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
    // 2. Deactivate nav links
    document.querySelectorAll('.nav-item').forEach(el => el.classList.remove('active'));

    // 3. Show target tab & activate link
    document.getElementById(`tab-${tabName}`).classList.add('active');

    // Find nav item by index mostly, or cleaner selector
    // Simple loop for now to find the one with onclick matching
    document.querySelectorAll('.nav-item').forEach(el => {
        if (el.getAttribute('onclick').includes(tabName)) {
            el.classList.add('active');
        }
    });

    // Update Header
    const titles = {
        'dashboard': 'Dashboard',
        'logs': 'Detection Logs',
        'vehicles': 'Vehicle Management'
    };
    document.getElementById('page-title').innerText = titles[tabName];
}

/* ================= API CALLS ================= */

// 1. Load Detections
function loadDetections() {
    fetch('/api/detections?filter_type=all')
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') {
                state.allDetections = data.data;
                state.filteredDetections = data.data; // Initial no filter
                renderTable();
            }
        })
        .catch(err => console.error(err));
}

// 2. Load Stats
function loadStats() {
    fetch('/api/stats')
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') {
                document.getElementById('total-detections-dash').innerText = data.total_detections;
                document.getElementById('vehicle-count-dash').innerText = Object.keys(data.vehicle_types).length;

                // Calculate today's
                const today = new Date().toISOString().slice(0, 10);
                const todayCount = state.allDetections.filter(d => d.date === today).length;
                document.getElementById('recent-detections-dash').innerText = todayCount;

                // Populate Mini Table (Top 5 Recent)
                const recentLogs = state.allDetections.slice(0, 5);
                const miniTbody = document.getElementById('recent-table-body');
                miniTbody.innerHTML = '';

                recentLogs.forEach(d => {
                    const tr = document.createElement('tr');
                    const timeStr = new Date(d.timestamp).toLocaleTimeString();
                    tr.innerHTML = `
                        <td style="color:var(--accent-color); font-family:'Orbitron'">${d.license_plate}</td>
                        <td>${d.vehicle_type}</td>
                        <td style="color:var(--text-secondary)">${timeStr}</td>
                    `;
                    miniTbody.appendChild(tr);
                });
            }
        });
}

// 3. Load Known Vehicles
function loadKnownVehicles() {
    fetch('/api/known-vehicles')
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') {
                state.knownVehicles = data.data;
                renderVehiclesGrid();
            }
        });
}

/* ================= RENDERING ================= */

function renderTable() {
    const tbody = document.getElementById('logs-table-body');
    tbody.innerHTML = '';

    // Pagination Logic
    const start = (state.currentPage - 1) * state.rowsPerPage;
    const end = start + state.rowsPerPage;
    const pageData = state.filteredDetections.slice(start, end);

    if (pageData.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding: 2rem;">No logs found</td></tr>`;
        return;
    }

    pageData.forEach((row, index) => {
        const tr = document.createElement('tr');

        // Status Badge Logic
        const isKnown = row.is_known;
        const statusHtml = isKnown
            ? `<span class="status-badge badge-known">Known: ${row.vehicle_name}</span>`
            : `<span class="status-badge badge-unknown">Unknown</span>`;

        // Format Date
        const dateObj = new Date(row.timestamp);
        const dateStr = dateObj.toLocaleDateString() + ' ' + dateObj.toLocaleTimeString();

        tr.innerHTML = `
            <td>${row.sno}</td>
            <td>${dateStr}</td>
            <td style="font-family:'Orbitron'; color:var(--accent-color)">${row.license_plate}</td>
            <td>${row.vehicle_type}</td>
            <td>${statusHtml}</td>
            <td>
                <button class="btn btn-primary" style="padding:0.4rem" onclick="viewImage(${row.id})">
                    <ion-icon name="image-outline"></ion-icon>
                </button>
            </td>
        `;
        tbody.appendChild(tr);
    });

    // Update Pagination UI
    document.getElementById('page-indicator').innerText = `Page ${state.currentPage} of ${Math.ceil(state.filteredDetections.length / state.rowsPerPage)}`;
}

function renderVehiclesGrid() {
    const grid = document.getElementById('known-vehicles-grid');
    grid.innerHTML = '';

    state.knownVehicles.forEach(v => {
        const card = document.createElement('div');
        card.className = 'v-card';
        card.innerHTML = `
            <h4>${v.vehicle_name}</h4>
            <div class="v-plate">${v.license_plate}</div>
            <div style="font-size:0.8rem; color:var(--text-secondary)">Type: ${v.vehicle_type}</div>
            <div class="v-actions">
                <button class="btn btn-outline" style="font-size:0.8rem" onclick="editVehicle(${v.id})">Edit</button>
                <button class="btn btn-outline" style="color:var(--danger-color); border-color:var(--danger-color); font-size:0.8rem" onclick="deleteVehicle(${v.id})">Delete</button>
            </div>
        `;
        grid.appendChild(card);
    });
}

/* ================= ACTIONS ================= */

window.saveVehicle = function () {
    const name = document.getElementById('v-name').value;
    const plate = document.getElementById('v-plate').value;
    const type = document.getElementById('v-type').value;

    if (!name || !plate) {
        showFeedback('Please fill all fields', 'error');
        return;
    }

    const payload = { vehicle_name: name, license_plate: plate, vehicle_type: type };
    const isEdit = state.editModeId !== null;
    const url = isEdit ? `/api/known-vehicles/${state.editModeId}` : '/api/known-vehicles';
    const method = isEdit ? 'PUT' : 'POST';

    fetch(url, {
        method: method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') {
                showFeedback('Vehicle Saved!', 'success');
                loadKnownVehicles();
                clearForm();
            } else {
                showFeedback(data.message, 'error');
            }
        });
}

window.deleteVehicle = function (id) {
    if (!confirm('Delete this vehicle?')) return;

    fetch(`/api/known-vehicles/${id}`, { method: 'DELETE' })
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') loadKnownVehicles();
        });
}

window.editVehicle = function (id) {
    const item = state.knownVehicles.find(v => v.id === id);
    if (item) {
        document.getElementById('v-name').value = item.vehicle_name;
        document.getElementById('v-plate').value = item.license_plate;
        document.getElementById('v-type').value = item.vehicle_type;
        state.editModeId = id;
        document.querySelector('.vehicle-form-card h3').innerText = "Edit Vehicle";
    }
}

window.clearForm = function () {
    document.getElementById('v-name').value = '';
    document.getElementById('v-plate').value = '';
    state.editModeId = null;
    document.querySelector('.vehicle-form-card h3').innerHTML = `<ion-icon name="add-circle-outline"></ion-icon> Add/Edit Vehicle`;
}

// Image Modal
window.viewImage = function (id) {
    fetch(`/api/image/${id}`)
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') {
                const modal = document.getElementById('image-modal');
                document.getElementById('modal-img').src = data.image_url;
                modal.style.display = 'flex';
            }
        });
}

window.closeModal = function () {
    document.getElementById('image-modal').style.display = 'none';
}

// Helpers
function showFeedback(msg, type) {
    const el = document.getElementById('form-feedback');
    el.innerText = msg;
    el.style.color = type === 'error' ? 'var(--danger-color)' : 'var(--success-color)';
    setTimeout(() => el.innerText = '', 3000);
}

// Search Filter (Simple frontend filter)
document.getElementById('license-search-inp').addEventListener('input', (e) => {
    const term = e.target.value.toLowerCase();
    state.filteredDetections = state.allDetections.filter(d =>
        d.license_plate.toLowerCase().includes(term) ||
        d.vehicle_type.toLowerCase().includes(term)
    );
    state.currentPage = 1;
    renderTable();
});
