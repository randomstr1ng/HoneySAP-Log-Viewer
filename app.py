from __future__ import annotations

import base64
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

LOG_LINE_RE = re.compile(
    r"^(?P<logger>\S+)\s*-\s*(?P<log_time>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2},\d{3})\s*-\s*(?P<level>[A-Z]+)\s*-\s*(?P<message>.*)$"
)

DEFAULT_LOG_PATH = "./honeysap-internal.log"

HTML = r'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Honeysap Live Log Viewer</title>
  <style>
    :root {
      --bg: #101214;
      --bg2: #171b20;
      --card: rgba(22, 26, 31, 0.94);
      --card2: rgba(31, 36, 43, 0.96);
      --text: #edf1f5;
      --muted: #a8b1bb;
      --border: #313845;
      --accent: #58c4a6;
      --danger: #ff7b7b;
      --warn: #ffcf70;
      --ok: #6bd69f;
      --neutral: #c8d0d8;
      --shadow: 0 12px 36px rgba(0,0,0,.32);
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; height: 100%; background: linear-gradient(180deg, var(--bg), #1b2028); color: var(--text); font-family: Inter, system-ui, sans-serif; }
    body { min-height: 100vh; min-height: 100dvh; }
    .wrap {
      width: 100%;
      max-width: none;
      margin: 0;
      padding: 12px;
      height: 100vh;
      height: 100dvh;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 22px;
      overflow: hidden;
      box-shadow: var(--shadow);
      backdrop-filter: blur(8px);
      height: 100%;
      display: flex;
      flex-direction: column;
    }
    .topbar {
      display: flex;
      flex-direction: column;
      gap: 14px;
      padding: 18px;
      border-bottom: 1px solid var(--border);
    }
    .title-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      flex-wrap: wrap;
    }
    .title h1 { font-size: 1.25rem; margin: 0; }
    .title p { margin: 4px 0 0; color: var(--muted); font-size: .93rem; }
    .controls {
      display: grid;
      grid-template-columns: 1.4fr 1fr 1fr 1fr 1fr auto auto auto auto auto auto;
      gap: 10px;
      align-items: center;
    }
    input[type="text"], input[type="number"], input[type="file"], select {
      width: 100%;
      background: var(--card2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 11px 12px;
      outline: none;
    }
    input::placeholder { color: #8f99a6; }
    button {
      background: #243039;
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 11px 14px;
      font-weight: 700;
      cursor: pointer;
    }
    button:hover { background: #2d3b45; }
    .toggle {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 0 4px;
      color: var(--muted);
      font-size: .9rem;
      white-space: nowrap;
    }
    details.colpicker {
      position: relative;
    }
    details.colpicker summary {
      list-style: none;
      background: #1b2950;
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 11px 14px;
      font-weight: 700;
      cursor: pointer;
      user-select: none;
      white-space: nowrap;
    }
    details.colpicker summary::-webkit-details-marker { display: none; }
    details.colpicker[open] summary { background: #223462; }
    .column-toggles {
      position: absolute;
      right: 0;
      top: calc(100% + 8px);
      z-index: 30;
      width: 240px;
      max-height: 320px;
      overflow: auto;
      background: var(--card2);
      border: 1px solid var(--border);
      border-radius: 14px;
      box-shadow: var(--shadow);
      padding: 10px;
      display: grid;
      gap: 8px;
    }
    .column-toggles label {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: .9rem;
      color: var(--text);
    }
    .stats {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      padding: 14px 18px;
      border-bottom: 1px solid var(--border);
    }
    .stat {
      background: rgba(255,255,255,.03);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 7px 12px;
      color: var(--muted);
      font-size: .9rem;
    }
    .layout {
      display: grid;
      grid-template-columns: minmax(0, 1.9fr) minmax(320px, .9fr);
      flex: 1;
      min-height: 0;
    }
    .table-wrap {
      overflow: auto;
      border-right: 1px solid var(--border);
      min-height: 0;
    }
    table {
      width: 100%;
      min-width: 100%;
      border-collapse: collapse;
    }
    th, td {
      padding: 10px 12px;
      text-align: left;
      vertical-align: top;
      border-bottom: 1px solid rgba(41, 54, 87, 0.8);
      font-size: .91rem;
    }
    th {
      position: sticky;
      top: 0;
      background: #1a2027;
      color: #d7e0ea;
      z-index: 5;
    }
    tbody tr:hover td { background: rgba(255,255,255,.02); }
    tbody tr.active td { background: rgba(88,196,166,.15); }
    .mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      word-break: break-word;
    }
    .small { font-size: .82rem; }
    .muted { color: var(--muted); }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border-radius: 999px;
      padding: 4px 8px;
      font-weight: 700;
      font-size: .78rem;
      border: 1px solid transparent;
      white-space: nowrap;
    }
    .b-login { background: rgba(255,107,107,.15); color: #ffc0c0; border-color: rgba(255,107,107,.4); }
    .b-func { background: rgba(88,196,166,.16); color: #d4f4ea; border-color: rgba(88,196,166,.45); }
    .b-pkt { background: rgba(185,195,223,.12); color: #d4dcf3; border-color: rgba(185,195,223,.23); }
    .b-appc { background: rgba(255,180,84,.15); color: #ffe0b4; border-color: rgba(255,180,84,.35); }
    .b-ok { background: rgba(51,209,122,.15); color: #caf7df; border-color: rgba(51,209,122,.35); }
    .b-info { background: rgba(185,195,223,.12); color: #d4dcf3; border-color: rgba(185,195,223,.23); }
    .side {
      overflow: auto;
      background: rgba(10,15,31,.25);
      min-height: 0;
    }
    .side-inner { padding: 16px; }
    .side h2 { margin: 0 0 12px; font-size: 1rem; }
    .detail-card {
      background: rgba(255,255,255,.03);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 12px;
      margin-bottom: 12px;
    }
    .kv {
      display: grid;
      grid-template-columns: 110px 1fr;
      gap: 8px;
      margin-bottom: 8px;
      font-size: .89rem;
    }
    .kv .k { color: var(--muted); }
    pre {
      margin: 0;
      white-space: pre-wrap;
      word-break: break-word;
      font-size: .82rem;
      line-height: 1.5;
      color: #e6eeff;
    }
    .danger { color: #ffb4b4; }
    .warn { color: #ffd7a1; }
    .hidden { display: none; }
    @media (max-width: 1300px) {
      .controls { grid-template-columns: 1fr 1fr 1fr 1fr 1fr auto auto auto; }
      .layout {
        grid-template-columns: 1fr;
        height: auto;
        min-height: auto;
      }
      .table-wrap { border-right: none; border-bottom: 1px solid var(--border); }
      .column-toggles {
        left: 0;
        right: auto;
      }
    }
    @media (max-width: 900px) {
      .controls { grid-template-columns: 1fr; }
      .wrap { padding: 8px; }
      .card { border-radius: 16px; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="topbar">
        <div class="title-row">
          <div class="title">
            <h1>Honeysap Live Log Viewer</h1>
            <p>Structured RFC / Gateway parser with details, parameters, sorting, and live refresh.</p>
          </div>
          <div class="muted small" id="lastUpdate">Not loaded yet</div>
        </div>
        <div class="controls">
          <input id="filepath" type="text" placeholder="/path/to/honeysap.log" value="./honeysap-internal.log">
          <input id="fileinput" type="file" accept=".log,.txt">
          <input id="search" type="text" placeholder="Search session, FM, user, password, parameters, IP...">
          <input id="functionFilter" type="text" placeholder="Function filter (comma-separated, use !term to exclude)">
          <select id="functionMode" title="Function filter mode">
            <option value="include">Show matching functions</option>
            <option value="exclude">Hide matching functions</option>
          </select>
          <select id="eventFilter"><option value="">All events</option></select>
          <select id="sortOrder">
            <option value="desc">Latest on top</option>
            <option value="asc">Oldest on top</option>
          </select>
          <label class="toggle"><input id="hideNoise" type="checkbox"> Hide packets</label>
          <label class="toggle"><input id="autoRefresh" type="checkbox" checked> Live</label>
          <input id="refreshSeconds" type="number" min="1" max="60" step="1" value="2" title="Refresh interval">
          <details class="colpicker" id="columnPicker">
            <summary>Columns</summary>
            <div class="column-toggles" id="columnToggles"></div>
          </details>
          <button id="loadBtn">Load</button>
        </div>
      </div>

      <div class="stats" id="stats"></div>

      <div class="layout">
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th data-col="time">Time</th>
                <th data-col="event">Event</th>
                <th data-col="session">Session</th>
                <th data-col="source">Source</th>
                <th data-col="service">Service</th>
                <th data-col="user">User</th>
                <th data-col="password">Password</th>
                <th data-col="function">Function</th>
                <th data-col="target">Target</th>
                <th data-col="parameters">Parameters</th>
              </tr>
            </thead>
            <tbody id="tbody"></tbody>
          </table>
        </div>
        <aside class="side">
          <div class="side-inner">
            <h2>Event details</h2>
            <div class="detail-card muted">Click a row to inspect the full parsed payload, RFC parameters, request/response preview, and session details.</div>
            <div id="details"></div>
          </div>
        </aside>
      </div>
    </div>
  </div>

<script>
let allRows = [];
let selectedId = null;
let timerId = null;
let lastSourceMode = "path";
const COLUMN_STORAGE_KEY = 'honeysap-visible-columns-v1';
const COLUMNS = [
  { key: 'time', label: 'Time' },
  { key: 'event', label: 'Event' },
  { key: 'session', label: 'Session' },
  { key: 'source', label: 'Source' },
  { key: 'service', label: 'Service' },
  { key: 'user', label: 'User' },
  { key: 'password', label: 'Password' },
  { key: 'function', label: 'Function' },
  { key: 'target', label: 'Target' },
  { key: 'parameters', label: 'Parameters' }
];

function getVisibleColumns() {
  try {
    const raw = localStorage.getItem(COLUMN_STORAGE_KEY);
    if (!raw) return new Set(COLUMNS.map(c => c.key));
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return new Set(COLUMNS.map(c => c.key));
    const valid = parsed.filter(k => COLUMNS.some(c => c.key === k));
    return new Set(valid.length ? valid : COLUMNS.map(c => c.key));
  } catch {
    return new Set(COLUMNS.map(c => c.key));
  }
}

function saveVisibleColumns(visibleSet) {
  localStorage.setItem(COLUMN_STORAGE_KEY, JSON.stringify([...visibleSet]));
}

function applyColumnVisibility() {
  const visible = getVisibleColumns();
  COLUMNS.forEach(col => {
    const show = visible.has(col.key);
    document.querySelectorAll(`[data-col="${col.key}"]`).forEach(el => {
      el.style.display = show ? '' : 'none';
    });
  });
}

function renderColumnToggles() {
  const visible = getVisibleColumns();
  const host = document.getElementById('columnToggles');
  host.innerHTML = COLUMNS.map(col => `
    <label>
      <input type="checkbox" data-col-toggle="${escapeHtml(col.key)}" ${visible.has(col.key) ? 'checked' : ''}>
      <span>${escapeHtml(col.label)}</span>
    </label>
  `).join('');
}

function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

function prettyJson(obj) {
  try {
    return JSON.stringify(obj, null, 2);
  } catch {
    return String(obj ?? '');
  }
}

function badgeClass(row) {
  const event = (row.event || '').toLowerCase();
  const level = (row.level || '').toLowerCase();
  if (event.includes('login')) return 'b-login';
  if (event.includes('function')) return 'b-func';
  if (event.includes('received packet')) return 'b-pkt';
  if (event.includes('appc')) return 'b-appc';
  if (event.includes('normal client')) return 'b-ok';
  if (level.includes('info')) return 'b-info';
  return 'b-info';
}

function shortParams(params) {
  if (!params || typeof params !== 'object' || Array.isArray(params)) return '';
  const entries = Object.entries(params);
  if (!entries.length) return '';
  return entries.slice(0, 3).map(([k, v]) => `${k}=${typeof v === 'object' ? '[...]' : v}`).join(' | ');
}

function updateStats(rows) {
  const sessions = new Set(rows.map(r => r.session).filter(Boolean)).size;
  const logins = rows.filter(r => (r.event || '').toLowerCase().includes('login')).length;
  const funcs = rows.filter(r => r.function_module).length;
  const creds = rows.filter(r => r.username || r.password || r.password_hash).length;
  const suspicious = rows.filter(r => r.password || (r.function_module || '').includes('RSAU_') || (r.function_module || '').includes('BAPI_USER_')).length;

  document.getElementById('stats').innerHTML = `
    <div class="stat">Rows: <strong>${rows.length}</strong></div>
    <div class="stat">Sessions: <strong>${sessions}</strong></div>
    <div class="stat">Logins: <strong>${logins}</strong></div>
    <div class="stat">Function calls: <strong>${funcs}</strong></div>
    <div class="stat">Credential-bearing rows: <strong>${creds}</strong></div>
    <div class="stat">Interesting rows: <strong>${suspicious}</strong></div>
  `;
}

function renderDetails(row) {
  const details = document.getElementById('details');
  if (!row) {
    details.innerHTML = '';
    return;
  }

  const source = row.source_ip ? `${row.source_ip}:${row.source_port || ''}` : '';
  const target = row.target_ip ? `${row.target_ip}:${row.target_port || ''}` : '';
  const sensitiveNote = row.password || row.password_hash
    ? '<div class="detail-card danger"><strong>Sensitive data present:</strong> this row includes credentials or hashes.</div>'
    : '';

  details.innerHTML = `
    ${sensitiveNote}
    <div class="detail-card">
      <div class="kv"><div class="k">Time</div><div class="mono">${escapeHtml(row.timestamp || row.log_time || '')}</div></div>
      <div class="kv"><div class="k">Event</div><div><span class="badge ${badgeClass(row)}">${escapeHtml(row.event || row.level || '')}</span></div></div>
      <div class="kv"><div class="k">Session</div><div class="mono">${escapeHtml(row.session || '')}</div></div>
      <div class="kv"><div class="k">Source</div><div class="mono">${escapeHtml(source)}</div></div>
      <div class="kv"><div class="k">Target</div><div class="mono">${escapeHtml(target)}</div></div>
      <div class="kv"><div class="k">User</div><div class="mono">${escapeHtml(row.username || row.user || '')}</div></div>
      <div class="kv"><div class="k">Password</div><div class="mono">${escapeHtml(row.password || '')}</div></div>
      <div class="kv"><div class="k">Hash</div><div class="mono">${escapeHtml(row.password_hash || '')}</div></div>
      <div class="kv"><div class="k">Function</div><div class="mono">${escapeHtml(row.function_module || '')}</div></div>
      <div class="kv"><div class="k">Target FM</div><div class="mono">${escapeHtml(row.target_function || '')}</div></div>
      <div class="kv"><div class="k">Conversation</div><div class="mono">${escapeHtml(row.conversation_id || '')}</div></div>
    </div>
    <div class="detail-card">
      <div class="muted small" style="margin-bottom:8px">RFC parameters</div>
      <pre>${escapeHtml(prettyJson(row.parameters || {}))}</pre>
    </div>
    <div class="detail-card">
      <div class="muted small" style="margin-bottom:8px">Data section</div>
      <pre>${escapeHtml(prettyJson(row.raw_data || {}))}</pre>
    </div>
    <div class="detail-card">
      <div class="muted small" style="margin-bottom:8px">Request / response preview</div>
      <pre>${escapeHtml(prettyJson({request_preview: row.request_preview, response_preview: row.response_preview}))}</pre>
    </div>
    <div class="detail-card">
      <div class="muted small" style="margin-bottom:8px">Raw event payload</div>
      <pre>${escapeHtml(prettyJson(row.raw_payload || {}))}</pre>
    </div>
  `;
}

function getFilteredRows() {
  const q = document.getElementById('search').value.trim().toLowerCase();
  const functionQuery = document.getElementById('functionFilter').value.trim().toLowerCase();
  const functionMode = document.getElementById('functionMode').value;
  const evt = document.getElementById('eventFilter').value;
  const hideNoise = document.getElementById('hideNoise').checked;
  const order = document.getElementById('sortOrder').value;
  const rawFunctionTerms = functionQuery
    ? functionQuery.split(',').map(v => v.trim()).filter(Boolean)
    : [];
  const negativeFunctionTerms = rawFunctionTerms
    .filter(term => term.startsWith('!'))
    .map(term => term.slice(1).trim())
    .filter(Boolean);
  const positiveFunctionTerms = rawFunctionTerms
    .filter(term => !term.startsWith('!'));

  let rows = allRows.filter(r => {
    if (hideNoise && (r.event || '').toLowerCase() === 'received packet') return false;
    if (evt && r.event !== evt) return false;

    if (positiveFunctionTerms.length || negativeFunctionTerms.length) {
      const haystack = `${r.function_module || ''} ${r.target_function || ''}`.toLowerCase();

      // Explicit negative terms always hide matching rows.
      if (negativeFunctionTerms.some(term => haystack.includes(term))) return false;

      const matched = positiveFunctionTerms.some(term => haystack.includes(term));
      if (positiveFunctionTerms.length && functionMode === 'include' && !matched) return false;
      if (positiveFunctionTerms.length && functionMode === 'exclude' && matched) return false;
    }

    if (!q) return true;
    return JSON.stringify(r).toLowerCase().includes(q);
  });

  rows.sort((a, b) => {
    const ta = Date.parse(a.timestamp_sort || a.timestamp || a.log_time || '') || 0;
    const tb = Date.parse(b.timestamp_sort || b.timestamp || b.log_time || '') || 0;
    return order === 'desc' ? tb - ta : ta - tb;
  });

  return rows;
}

function renderTable() {
  const rows = getFilteredRows();
  const tbody = document.getElementById('tbody');
  tbody.innerHTML = rows.map(r => {
    const source = r.source_ip ? `${escapeHtml(r.source_ip)}:${escapeHtml(r.source_port || '')}` : '';
    const params = shortParams(r.parameters);
    const active = selectedId === r.id ? 'active' : '';
    return `
      <tr class="${active}" data-id="${escapeHtml(r.id)}">
        <td data-col="time" class="mono nowrap small">${escapeHtml(r.timestamp || r.log_time || '')}</td>
        <td data-col="event"><span class="badge ${badgeClass(r)}">${escapeHtml(r.event || r.level || '')}</span></td>
        <td data-col="session" class="mono small">${escapeHtml(r.session || '')}</td>
        <td data-col="source" class="mono small">${source}</td>
        <td data-col="service">${escapeHtml(r.service || '')}</td>
        <td data-col="user" class="mono">${escapeHtml(r.username || r.user || '')}</td>
        <td data-col="password" class="mono ${r.password ? 'danger' : ''}">${escapeHtml(r.password || '')}</td>
        <td data-col="function" class="mono">${escapeHtml(r.function_module || '')}</td>
        <td data-col="target" class="mono">${escapeHtml(r.target_function || '')}</td>
        <td data-col="parameters" class="mono small ${params ? 'warn' : 'muted'}">${escapeHtml(params)}</td>
      </tr>
    `;
  }).join('');

  updateStats(rows);
  applyColumnVisibility();

  document.querySelectorAll('#tbody tr').forEach(rowEl => {
    rowEl.addEventListener('click', () => {
      selectedId = rowEl.dataset.id;
      const found = allRows.find(r => r.id === selectedId);
      renderTable();
      renderDetails(found);
    });
  });

  if (selectedId) {
    const selected = allRows.find(r => r.id === selectedId);
    if (selected) renderDetails(selected);
  }
}

function populateEventFilter() {
  const select = document.getElementById('eventFilter');
  const current = select.value;
  const values = [...new Set(allRows.map(r => r.event).filter(Boolean))].sort();
  select.innerHTML = '<option value="">All events</option>' + values.map(v => `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`).join('');
  if (values.includes(current)) select.value = current;
}

async function loadFromPath(silent=false) {
  const path = document.getElementById('filepath').value.trim();
  lastSourceMode = 'path';
  const res = await fetch('/api/parse-path', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({path})
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Failed to parse path');
  allRows = data.rows || [];
  populateEventFilter();
  renderTable();
  if (!silent) document.getElementById('lastUpdate').textContent = `Loaded ${allRows.length} rows • ${new Date().toLocaleTimeString()}`;
  else document.getElementById('lastUpdate').textContent = `Auto-refreshed • ${new Date().toLocaleTimeString()}`;
}

async function loadFromFile(file) {
  lastSourceMode = 'upload';
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch('/api/upload', {method: 'POST', body: formData});
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Failed to upload');
  allRows = data.rows || [];
  populateEventFilter();
  renderTable();
  document.getElementById('lastUpdate').textContent = `Uploaded ${file.name} • ${new Date().toLocaleTimeString()}`;
}

function startAutoRefresh() {
  stopAutoRefresh();
  if (!document.getElementById('autoRefresh').checked) return;
  if (lastSourceMode !== 'path') return;
  const sec = Math.max(1, Math.min(60, Number(document.getElementById('refreshSeconds').value || 2)));
  timerId = setInterval(async () => {
    try {
      await loadFromPath(true);
    } catch (err) {
      console.error(err);
      document.getElementById('lastUpdate').textContent = `Refresh failed • ${err.message}`;
    }
  }, sec * 1000);
}

function stopAutoRefresh() {
  if (timerId) {
    clearInterval(timerId);
    timerId = null;
  }
}

async function handleLoad() {
  const file = document.getElementById('fileinput').files[0];
  try {
    if (file) {
      await loadFromFile(file);
    } else {
      await loadFromPath(false);
    }
    startAutoRefresh();
  } catch (err) {
    document.getElementById('lastUpdate').textContent = err.message;
    console.error(err);
  }
}

document.getElementById('loadBtn').addEventListener('click', handleLoad);
document.getElementById('search').addEventListener('input', renderTable);
document.getElementById('functionFilter').addEventListener('input', renderTable);
document.getElementById('functionMode').addEventListener('change', renderTable);
document.getElementById('eventFilter').addEventListener('change', renderTable);
document.getElementById('hideNoise').addEventListener('change', renderTable);
document.getElementById('sortOrder').addEventListener('change', renderTable);
document.getElementById('autoRefresh').addEventListener('change', startAutoRefresh);
document.getElementById('refreshSeconds').addEventListener('change', startAutoRefresh);
document.getElementById('columnToggles').addEventListener('change', (event) => {
  const target = event.target;
  if (!(target instanceof HTMLInputElement)) return;
  if (!target.matches('[data-col-toggle]')) return;

  const key = target.dataset.colToggle;
  if (!key) return;

  const visible = getVisibleColumns();
  if (target.checked) {
    visible.add(key);
  } else {
    visible.delete(key);
    // Always keep at least one column visible.
    if (!visible.size) {
      visible.add('event');
      renderColumnToggles();
    }
  }
  saveVisibleColumns(visible);
  applyColumnVisibility();
});

window.addEventListener('load', async () => {
  renderColumnToggles();
  applyColumnVisibility();
  try {
    await loadFromPath(false);
    startAutoRefresh();
  } catch (err) {
    document.getElementById('lastUpdate').textContent = 'Set a valid path and click Load';
  }
});
</script>
</body>
</html>
'''


def normalize_timestamp(ts: str | None) -> str | None:
    if not ts:
        return ts
    try:
        if "," in ts:
            return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S,%f").isoformat()
        return datetime.fromisoformat(ts).isoformat()
    except Exception:
        return ts


def decode_b64_preview(value: str, limit: int = 120) -> str:
    if not value:
        return ""
    try:
        decoded = base64.b64decode(value, validate=True)
        return decoded.decode("utf-8", errors="replace")[:limit]
    except Exception:
        return value[:limit]


def extract_login_inputs(event: Any, data: dict[str, Any]) -> tuple[str, str]:
  if "login" not in str(event or "").lower():
    return "", ""

  inputs = data.get("inputs")
  if not isinstance(inputs, list):
    return "", ""

  username = str(inputs[0]).strip() if len(inputs) >= 1 and inputs[0] is not None else ""
  password = str(inputs[1]).strip() if len(inputs) >= 2 and inputs[1] is not None else ""
  return username, password


def parse_line(line: str, line_no: int) -> dict[str, Any] | None:
    match = LOG_LINE_RE.match(line.rstrip("\n"))
    if not match:
        return None

    base = match.groupdict()
    message = base["message"]
    row: dict[str, Any] = {
        "id": f"line-{line_no}",
        "line_no": line_no,
        "logger": base.get("logger"),
        "log_time": base.get("log_time"),
        "timestamp": base.get("log_time"),
        "timestamp_sort": normalize_timestamp(base.get("log_time")),
        "level": base.get("level"),
        "event": message,
        "raw_payload": {},
        "raw_data": {},
        "parameters": {},
        "request_preview": "",
        "response_preview": "",
    }

    if not message.startswith("{"):
        return row

    try:
        payload = json.loads(message)
    except json.JSONDecodeError:
        row["event"] = "Unparsed JSON"
        row["raw_message"] = message
        return row

    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    params = data.get("parameters") if isinstance(data.get("parameters"), dict) else {}
    login_username, login_password = extract_login_inputs(payload.get("event"), data)

    row.update(
        {
            "timestamp": payload.get("timestamp") or base.get("log_time"),
            "timestamp_sort": normalize_timestamp(payload.get("timestamp") or base.get("log_time")),
            "session": payload.get("session"),
            "event": payload.get("event"),
            "service": payload.get("service"),
            "source_ip": payload.get("source_ip"),
            "source_port": payload.get("source_port"),
            "target_ip": payload.get("target_ip"),
            "target_port": payload.get("target_port"),
            "request_preview": decode_b64_preview(payload.get("request", "")),
            "response_preview": decode_b64_preview(payload.get("response", "")),
            "func_type": data.get("func_type"),
            "conversation_id": data.get("conversation_id"),
            "function_module": data.get("function_module"),
            "target_function": data.get("target_function"),
            "username": data.get("username") or login_username,
            "user": data.get("user"),
            "password": data.get("password") or login_password,
            "password_hash": data.get("password_hash"),
            "client_number": data.get("client_number"),
            "client_ip": data.get("client_ip"),
            "client_hostname": data.get("client_hostname"),
            "destination": data.get("destination"),
            "program": data.get("program"),
            "req_type": data.get("req_type"),
            "parameters": params,
            "raw_data": data,
            "raw_payload": payload,
        }
    )
    return row


def parse_text(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        parsed = parse_line(line, idx)
        if parsed:
            rows.append(parsed)
    return rows


@app.get("/")
def index():
    return render_template_string(HTML)


@app.post("/api/parse-path")
def api_parse_path():
    body = request.get_json(force=True)
    path = (body.get("path") or DEFAULT_LOG_PATH).strip()
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        return jsonify({"error": f"File not found: {path}", "rows": []}), 404

    text = file_path.read_text(encoding="utf-8", errors="replace")
    return jsonify({"rows": parse_text(text)})


@app.post("/api/upload")
def api_upload():
    uploaded = request.files.get("file")
    if not uploaded:
        return jsonify({"error": "No file uploaded", "rows": []}), 400

    text = uploaded.read().decode("utf-8", errors="replace")
    return jsonify({"rows": parse_text(text)})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
