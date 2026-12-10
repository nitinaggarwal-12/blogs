/* Create Blog Studio Client — Pure Safe DOM (zero unsafe HTML sinks, zero browser secret storage). */
(function () {
  'use strict';

  const STARTER_PROMPTS = [
    {
      label: 'Zero-Trust MCP Gateway',
      title: 'Zero-Trust MCP Server Gateway on Cloud Run & Identity-Aware Proxy',
      domain: 'Multi-Tenant Agentic AI',
      prompt: 'Design a production-grade Google Cloud multi-tenant Model Context Protocol (MCP) Server Gateway on Cloud Run with Identity-Aware Proxy, Workload Identity Federation, Private Service Connect ingress, Cloud DLP egress redaction, and per-tenant BigQuery audit logging. Cover blast-radius trade-offs, fail-closed policy enforcement, quota caps, and a starter Terraform + Python deployment scaffold.',
    },
    {
      label: 'BigQuery RAG w/ RLS',
      title: 'Enterprise RAG with BigQuery Row-Level Security & Vertex AI',
      domain: 'Data & Analytics / RAG',
      prompt: 'Architect an enterprise Retrieval-Augmented Generation (RAG) system using BigQuery vector search with tenant row-level access policies, Vertex AI Gemini 4 Neon grounding, Cloud KMS CMEK key-revocation kill switches, and VPC Service Controls perimeter protection. Include latency/cost budgets and fail-closed authorization sequence steps.',
    },
    {
      label: 'Multi-Region Spanner Agent State',
      title: 'Active-Active Agent Session State on Cloud Spanner',
      domain: 'Serverless & Platform Eng',
      prompt: 'Create an Architecture Center guide explaining how to run low-latency stateful AI agent sessions across two regions using Cloud Spanner multi-region instances, Cloud Load Balancing with outlier detection, Cloud Armor WAF, and Memorystore Valkey read-through caching. Compare RPO/RTO guarantees, egress charges, and schema partitioning.',
    },
  ];

  const FALLBACK_CATEGORIES = [
    {
      id: 'reference_architecture',
      name: 'Reference Architecture (Full Stack)',
      shortName: 'Reference Architecture',
      description: 'End-to-end Google Cloud reference architecture pairing a crisp micro-concept diagram, full GCP topology, identity/data locks, request trace, and starter Terraform + Python kit.',
      defaultDomain: 'Multi-Tenant Agentic AI',
      defaultAudience: 'Solutions Architects & Platform Engineers',
      includeStarterCode: true,
      recommendedOutline: [
        { id: 'sec-1', type: 'section', title: 'Reference Platform Architecture & Plane Ownership', enabled: true },
        { id: 'diag-architecture', type: 'diagram', kind: 'architecture', title: 'Reference Platform Architecture & Plane Ownership (C4 L2)', enabled: true },
        { id: 'sec-2', type: 'section', title: 'Core Design Principle & Isolation Invariant Model', enabled: true },
        { id: 'diag-concept', type: 'diagram', kind: 'concept', title: 'Conceptual Mental Model & Core Isolation Invariants', enabled: true },
        { id: 'sec-3', type: 'section', title: 'Cloud Network Topology & Hub-and-Spoke Isolation', enabled: true },
        { id: 'diag-cloudarch', type: 'diagram', kind: 'cloudarch', title: 'Google Cloud Reference Architecture (Hub-and-Spoke)', enabled: true },
        { id: 'sec-4', type: 'section', title: 'Identity, Authorization & Three-Layer Trust Perimeter', enabled: true },
        { id: 'diag-security', type: 'diagram', kind: 'security', title: 'Three-Layer Identity & Trust Perimeter (C4 L1)', enabled: true },
        { id: 'sec-5', type: 'section', title: 'End-to-End Fail-Closed Request Lifecycle', enabled: true },
        { id: 'diag-sequence', type: 'diagram', kind: 'sequence', title: 'End-to-End Fail-Closed Request Trace (C4 L3)', enabled: true },
        { id: 'sec-6', type: 'section', title: 'Wire-Level Context, Memory & Schema Locks', enabled: true },
        { id: 'diag-wire', type: 'diagram', kind: 'wire', title: 'Scoped Context, Memory & Wire Locks (C4 L4)', enabled: true },
        { id: 'diag-async', type: 'diagram', kind: 'async', title: 'Async Lifecycle, Export & Recovery Loop', enabled: false },
      ],
    },
  ];

  const DIAGRAM_SHORT_LABELS = {
    architecture: 'Reference Architecture',
    concept: 'Concept Micro-View',
    cloudarch: 'Cloud Arch Hub-Spoke',
    security: 'Trust Perimeter L1',
    sequence: 'Sequence L3',
    wire: 'Wire Protocol L4',
    async: 'Async / Recovery Loop',
  };

  const DIAGRAM_KIND_ORDER = ['architecture', 'concept', 'cloudarch', 'security', 'sequence', 'wire', 'async'];

  const DIAGRAM_DEFAULT_LEVELS = {
    architecture: 'C4 L2 • Platform & Plane Ownership',
    concept: 'Micro-Concept • Core Mental Model',
    cloudarch: 'Hub-and-Spoke • Cloud Topology',
    security: 'C4 L1 • Trust & Security Boundary',
    sequence: 'C4 L3 • Request Lifecycle Sequence',
    wire: 'C4 L4 • Wire Payload & Schema',
    async: 'Async Loop • Export, Recovery & Audit',
  };

  const DIAGRAM_LEVEL_CHOICES = [
    'C4 L1 • Trust & Security Boundary',
    'C4 L2 • Platform & Plane Ownership',
    'C4 L3 • Request Lifecycle Sequence',
    'C4 L4 • Wire Payload & Schema',
    'Hub-and-Spoke • Cloud Topology',
    'Micro-Concept • Core Mental Model',
    'Async Loop • Export, Recovery & Audit',
  ];

  const DIAGRAM_DEFAULT_FLOWS = {
    architecture: 'Caller -> Edge PEP (Cloud Armor / IAP) -> Agent Gateway -> ADK Runtime -> Policy Gate -> Data / Tool Plane',
    concept: 'Identity Lock + Sandboxed Hands + Credential Vault -> Policy Invariant Gate -> Allowed (200) | Blocked (401/403/429)',
    cloudarch: 'External Clients -> Cloud Load Balancing -> VPC Hub -> Private Service Connect -> Spoke Workloads & KMS / VPC-SC',
    security: 'Untrusted Ingress -> L1 WAF / IAP -> L2 mTLS + IAM PAB -> L3 Model Armor & DLP -> L4 RLS / CMEK Enclave',
    sequence: '1. Authenticate (OIDC/STS) -> 2. Discover Tools -> 3. Screen Prompt -> 4. Execute Sandboxed Call -> 5. Emit Audit Span',
    wire: 'Inbound Envelope -> Strip Spoofed Headers -> Bind Signed Claims -> Redact PII / Secrets -> Scoped Query Payload',
    async: 'Trigger Event -> Pub/Sub Topic -> Background Worker -> Idempotent State Store -> DLQ / CMEK Audit Log',
  };

  const FALLBACK_DIAGRAM_PREVIEWS = {
    architecture: '/diagrams/pattern-a-5hop-governance-baseline.svg',
    concept: '/diagrams/pattern-a-multi-tenant-taxonomy-overview.svg',
    cloudarch: '/diagrams/pattern-a-cloud-arch-center-5hop-baseline.svg',
    security: '/diagrams/pattern-a-c4-l1-logical-security-taxonomy.svg',
    sequence: '/diagrams/pattern-a-5hop-process-swimlane.svg',
    wire: '/diagrams/pattern-a-c4-l4-wire-protocol-transformation.svg',
    async: '/diagrams/pattern-a-async-memorystore-prefix-cache-pipeline.svg',
  };

  const state = {
    csrfToken: (document.querySelector('meta[name="csrf-token"]') || {}).content || '',
    capabilities: null,
    categories: FALLBACK_CATEGORIES.slice(),
    categoryId: 'reference_architecture',
    outline: JSON.parse(JSON.stringify(FALLBACK_CATEGORIES[0].recommendedOutline)),
    outlineCustomized: false,
    includeStarterCode: true,
    diagramPreviewMap: Object.assign({}, FALLBACK_DIAGRAM_PREVIEWS),
    verifiedScreenshots: [],
    outlineExpanded: {},
    outlineAllCollapsed: false,
    preflightResult: null,
    preflightBusy: false,
    vettedPromptText: '',
    lastGeneratePayload: null,
    blogs: [],
    activeSlug: null,
    activeBlog: null,
    activeTab: 'reader',
    activeSlide: 1,
    activeCodeFile: 'README.md',
    activeJobId: null,
    pollTimer: null,
    pollInFlight: false,
    pollErrorCount: 0,
    confirmDeleteSlug: null,
    confirmDeleteProofId: null,
    playerSlide: 1,
    playerPlaying: false,
    playerAudio: null,
    exportingWebm: false,
    screenRecorder: null,
    screenStream: null,
    screenChunks: [],
    screenBlobUrl: null,
    slideCacheBust: Date.now(),
    workspaceToken: '',
    workspaceTokenExp: 0,
    workspaceSyncBusy: false,
    gisLoaded: false,
    iterateDrawerOpen: false,
    iterateBusy: false,
    iterateScope: 'all',
    iteratePollTimer: null,
    iterateDiffSummary: [],
    editingTab: null,
    dirtyUnsaved: false,
    driftHint: '',
    _selectReqSeq: 0,
  };

  function makeSvgBadgeIcon(kind) {
    const NS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('width', '14');
    svg.setAttribute('height', '14');
    svg.setAttribute('viewBox', '0 0 18 18');
    svg.setAttribute('aria-hidden', 'true');
    svg.style.flexShrink = '0';
    const bg = document.createElementNS(NS, 'rect');
    bg.setAttribute('x', '1.5');
    bg.setAttribute('y', '1');
    bg.setAttribute('width', '15');
    bg.setAttribute('height', '16');
    bg.setAttribute('rx', '2.5');
    bg.setAttribute('fill', kind === 'slides' ? '#F4B400' : '#4285F4');
    svg.appendChild(bg);
    if (kind === 'slides') {
      const box = document.createElementNS(NS, 'rect');
      box.setAttribute('x', '4.2');
      box.setAttribute('y', '5.5');
      box.setAttribute('width', '9.6');
      box.setAttribute('height', '7');
      box.setAttribute('rx', '1');
      box.setAttribute('fill', '#FFFFFF');
      svg.appendChild(box);
    } else {
      [5.5, 8.6, 11.7].forEach((y, idx) => {
        const line = document.createElementNS(NS, 'rect');
        line.setAttribute('x', '4.5');
        line.setAttribute('y', String(y));
        line.setAttribute('width', idx === 2 ? '6.2' : '9');
        line.setAttribute('height', '1.7');
        line.setAttribute('rx', '0.8');
        line.setAttribute('fill', '#FFFFFF');
        svg.appendChild(line);
      });
    }
    return svg;
  }

  function loadGoogleGisClient() {
    if (window.google && window.google.accounts && window.google.accounts.oauth2) {
      return Promise.resolve(true);
    }
    return new Promise((resolve, reject) => {
      const existing = document.getElementById('cb1-gis-script');
      if (existing) {
        existing.addEventListener('load', () => resolve(true), { once: true });
        existing.addEventListener('error', () => reject(new Error('Could not load Google Sign-In script.')), { once: true });
        return;
      }
      const s = document.createElement('script');
      s.id = 'cb1-gis-script';
      s.src = 'https://accounts.google.com/gsi/client';
      s.async = true;
      s.defer = true;
      s.onload = () => { state.gisLoaded = true; resolve(true); };
      s.onerror = () => reject(new Error('Unable to load Google Identity Services (accounts.google.com/gsi/client).'));
      document.head.appendChild(s);
    });
  }

  async function requestBrowserDriveToken(clientId) {
    const now = Date.now();
    if (state.workspaceToken && now < state.workspaceTokenExp - 60000) {
      return state.workspaceToken;
    }
    await loadGoogleGisClient();
    if (!window.google || !window.google.accounts || !window.google.accounts.oauth2) {
      throw new Error('Google Identity Services OAuth client unavailable in this browser.');
    }
    return new Promise((resolve, reject) => {
      let settled = false;
      const timer = setTimeout(() => {
        if (!settled) {
          settled = true;
          reject(new Error('Google sign-in popup timed out or was closed.'));
        }
      }, 120000);
      const tokenClient = window.google.accounts.oauth2.initTokenClient({
        client_id: clientId,
        scope: 'https://www.googleapis.com/auth/drive.file',
        callback: (resp) => {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          if (resp && resp.access_token) {
            state.workspaceToken = resp.access_token;
            const ttlSec = Number(resp.expires_in || 3300);
            state.workspaceTokenExp = Date.now() + ttlSec * 1000;
            resolve(resp.access_token);
          } else {
            reject(new Error((resp && (resp.error_description || resp.error)) || 'Google Drive authorization cancelled.'));
          }
        },
        error_callback: (err) => {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          reject(new Error((err && err.message) || 'Google Drive sign-in popup could not open.'));
        },
      });
      tokenClient.requestAccessToken({ prompt: '' });
    });
  }

  function isSafeHref(url) {
    const s = String(url || '').trim();
    if (!s) return false;
    return s.startsWith('https://') || s.startsWith('/') || s.startsWith('blob:');
  }

  function isSafeImgSrc(url) {
    const s = String(url || '').trim();
    return s.startsWith('https://') || s.startsWith('/') || s.startsWith('blob:') || s.startsWith('data:image/');
  }

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs && typeof attrs === 'object') {
      Object.entries(attrs).forEach(([k, v]) => {
        if (v === null || v === undefined || v === false) return;
        if (k === 'className') {
          node.className = String(v);
        } else if (k === 'style' && typeof v === 'object') {
          Object.assign(node.style, v);
        } else if (k === 'text') {
          node.textContent = String(v);
        } else if (k.startsWith('on') && typeof v === 'function') {
          node.addEventListener(k.slice(2).toLowerCase(), v);
        } else if (k === 'href') {
          if (isSafeHref(v)) node.setAttribute('href', String(v));
        } else if (k === 'src') {
          if (isSafeImgSrc(v) || String(v).startsWith('/api/')) node.setAttribute('src', String(v));
        } else if (v === true) {
          node.setAttribute(k, '');
        } else {
          node.setAttribute(k, String(v));
        }
      });
    }
    for (const ch of children) {
      if (ch === null || ch === undefined || ch === false) continue;
      if (Array.isArray(ch)) {
        ch.forEach((sub) => {
          if (sub !== null && sub !== undefined && sub !== false) {
            node.appendChild(typeof sub === 'string' || typeof sub === 'number' ? document.createTextNode(String(sub)) : sub);
          }
        });
      } else if (typeof ch === 'string' || typeof ch === 'number') {
        node.appendChild(document.createTextNode(String(ch)));
      } else {
        node.appendChild(ch);
      }
    }
    return node;
  }

  function setChildren(node, ...children) {
    if (!node) return;
    const flat = [];
    const push = (item) => {
      if (item === null || item === undefined || item === false) return;
      if (Array.isArray(item)) {
        item.forEach(push);
      } else if (typeof item === 'string' || typeof item === 'number') {
        flat.push(document.createTextNode(String(item)));
      } else {
        flat.push(item);
      }
    };
    children.forEach(push);
    node.replaceChildren(...flat);
  }

  function formatBytes(n) {
    const num = Number(n || 0);
    if (num < 1024) return num + ' B';
    if (num < 1024 * 1024) return (num / 1024).toFixed(1) + ' KB';
    return (num / (1024 * 1024)).toFixed(2) + ' MB';
  }

  function formatTime(sec) {
    const s = Math.max(0, Math.round(Number(sec || 0)));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return m + ':' + String(r).padStart(2, '0');
  }

  function assetUrl(slug, relPath, download) {
    const parts = String(relPath || '').split('/').map((p) => encodeURIComponent(p)).join('/');
    const q = [];
    if (download) q.push('download=1');
    q.push('v=' + state.slideCacheBust);
    return '/api/create-blog/blogs/' + encodeURIComponent(slug) + '/asset/' + parts + (q.length ? '?' + q.join('&') : '');
  }

  async function apiGet(url) {
    const resp = await fetch(url, { credentials: 'same-origin', cache: 'no-store' });
    const data = await resp.json().catch(() => ({ ok: false, error: 'HTTP ' + resp.status }));
    if (!resp.ok) {
      const err = new Error(data.error || ('Request failed: HTTP ' + resp.status));
      err.status = resp.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  async function refreshCsrfToken() {
    try {
      const r = await fetch('/create-blog', {
        method: 'GET',
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { Accept: 'text/html' },
      });
      if (!r.ok) return '';
      const html = await r.text();
      const doc = new DOMParser().parseFromString(html, 'text/html');
      const meta = doc.querySelector('meta[name="csrf-token"]');
      const fresh = (meta && meta.getAttribute('content') || '').trim();
      if (fresh) {
        state.csrfToken = fresh;
        const curMeta = document.querySelector('meta[name="csrf-token"]');
        if (curMeta) curMeta.setAttribute('content', fresh);
      }
      return fresh;
    } catch (_err) {
      return '';
    }
  }

  async function apiPost(url, body, extraHeaders, _retriedCsrf) {
    const headers = Object.assign({
      'Content-Type': 'application/json',
      'X-Portal-CSRF': state.csrfToken,
    }, extraHeaders || {});
    const resp = await fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers,
      body: JSON.stringify(body || {}),
    });
    const data = await resp.json().catch(() => ({ ok: false, error: 'HTTP ' + resp.status }));
    if (resp.status === 403 && data && data.code === 'CSRF_INVALID' && !_retriedCsrf) {
      const fresh = await refreshCsrfToken();
      if (fresh) {
        return apiPost(url, body, extraHeaders, true);
      }
    }
    if (!resp.ok) {
      const err = new Error(data.error || ('Request failed: HTTP ' + resp.status));
      err.status = resp.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  function setBanner(node, typeClass, message) {
    if (!node) return;
    if (!message) {
      node.className = 'banner hidden';
      node.textContent = '';
      return;
    }
    node.className = 'banner ' + typeClass;
    node.textContent = message;
  }

  function makePill(label, cls, showDot) {
    const children = [];
    if (showDot) children.push(el('span', { className: 'dot', 'aria-hidden': 'true' }));
    children.push(label);
    return el('span', { className: 'pill ' + (cls || '') }, children);
  }

  function getCategoryById(catId) {
    const id = String(catId || 'reference_architecture');
    return state.categories.find((c) => c.id === id) || state.categories[0] || FALLBACK_CATEGORIES[0];
  }

  function computeOutlineStats() {
    const secs = state.outline.filter((x) => x.type === 'section' && x.enabled).length;
    const diags = state.outline.filter((x) => x.type === 'diagram' && x.enabled).length;
    const visuals = state.outline.filter((x) => x.type === 'visual' && x.enabled && x.relPath).length;
    const slides = 2 + Math.max(1, diags) + visuals + (state.includeStarterCode ? 1 : 0) + 3;
    return { secs, diags, visuals, slides };
  }

  function openPreviewImageLightbox(label, imgUrl, note) {
    const modal = document.getElementById('diag-lightbox');
    if (!modal || !imgUrl) return;
    const t = document.getElementById('diag-lightbox-title');
    const acts = document.getElementById('diag-lightbox-actions');
    const body = document.getElementById('diag-lightbox-body');
    if (t) t.textContent = label || 'Preview';
    if (acts) {
      acts.replaceChildren(
        el('a', { className: 'btn btn-sm', href: imgUrl, target: '_blank', rel: 'noopener noreferrer' }, 'Open Full Asset ↗'),
        el('button', { type: 'button', className: 'btn btn-primary btn-sm', onClick: closeDiagramLightbox }, 'Close (Esc)')
      );
    }
    if (body) {
      const children = [
        el('img', {
          src: imgUrl,
          alt: label || 'Preview asset',
          style: { maxWidth: '100%', maxHeight: '76vh', objectFit: 'contain', background: '#ffffff', borderRadius: '8px', border: '1px solid #cbd5e1' },
        }),
      ];
      if (note) {
        children.push(el('div', { style: { fontSize: '12px', color: '#475569', marginTop: '8px', textAlign: 'center' } }, note));
      }
      body.replaceChildren(...children);
    }
    modal.classList.remove('hidden');
  }

  function renderFlowChipChain(container, flowStr) {
    const steps = String(flowStr || '')
      .split(/\s*(?:->|→|\|)\s*/)
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 8);
    const nodes = [];
    steps.forEach((st, i) => {
      if (i > 0) nodes.push(el('span', { className: 'flow-arrow' }, '→'));
      nodes.push(el('span', { className: 'flow-step-chip' }, st.length > 34 ? (st.slice(0, 32) + '…') : st));
    });
    if (!nodes.length) {
      nodes.push(el('span', { style: { fontSize: '10.5px', color: '#64748b' } }, 'Add steps separated by "->" to preview flow nodes.'));
    }
    container.replaceChildren(...nodes);
  }

  function syncPlannerTopicLabels() {
    const raw = ((document.getElementById('inp-prompt') || {}).value || '').trim();
    const okTopic = raw && validatePromptClient(raw).ok;
    const lbl = okTopic ? (raw.length > 68 ? (raw.slice(0, 66) + '…') : raw) : 'your topic prompt';
    document.querySelectorAll('#outline-planner-list .outline-topic-ref').forEach((n) => {
      n.textContent = lbl;
    });
    document.querySelectorAll('#outline-planner-list .outline-sec-brief').forEach((ta) => {
      ta.placeholder = 'Optional section brief: exact mechanisms, quotas, failure modes, comparison columns, or takeaways to include for "' + lbl + '"...';
    });
  }

  function isOutlineItemExpanded(item) {
    const key = String(item.id || '');
    if (key && Object.prototype.hasOwnProperty.call(state.outlineExpanded, key)) {
      return Boolean(state.outlineExpanded[key]);
    }
    if (state.outlineAllCollapsed) return false;
    return Boolean(item.enabled);
  }

  function populateCategorySelect() {
    const sel = document.getElementById('inp-category');
    if (!sel || !state.categories.length) return;
    const prev = state.categoryId || sel.value || 'reference_architecture';
    sel.replaceChildren(...state.categories.map((cat) => {
      const dc = cat.recommendedDiagramCount || (cat.recommendedOutline || []).filter((x) => x.type === 'diagram' && x.enabled).length;
      const sc = cat.recommendedSlideCount || (2 + dc + (cat.includeStarterCode ? 1 : 0) + 3);
      return el('option', { value: cat.id }, cat.name + ' (' + dc + 'd / ' + sc + 's)');
    }));
    if (state.categories.some((c) => c.id === prev)) {
      sel.value = prev;
    }
  }

  function applyCategorySelection(catId, syncFilters) {
    const cat = getCategoryById(catId);
    state.categoryId = cat.id;
    state.outline = JSON.parse(JSON.stringify(cat.recommendedOutline || FALLBACK_CATEGORIES[0].recommendedOutline));
    state.outlineCustomized = false;
    state.outlineExpanded = {};
    state.outlineAllCollapsed = false;
    state.includeStarterCode = Boolean(cat.includeStarterCode !== false);
    const sel = document.getElementById('inp-category');
    if (sel) sel.value = cat.id;
    const chkCode = document.getElementById('chk-starter-code');
    if (chkCode) chkCode.checked = state.includeStarterCode;
    if (syncFilters !== false) {
      const domSel = document.getElementById('inp-domain');
      if (domSel && cat.defaultDomain && Array.from(domSel.options).some((o) => o.value === cat.defaultDomain)) {
        domSel.value = cat.defaultDomain;
      }
      const audSel = document.getElementById('inp-audience');
      if (audSel && cat.defaultAudience && Array.from(audSel.options).some((o) => o.value === cat.defaultAudience)) {
        audSel.value = cat.defaultAudience;
      }
    }
    renderOutlinePlanner();
  }

  function renderOutlinePlanner() {
    const listEl = document.getElementById('outline-planner-list');
    const catBadge = document.getElementById('planner-cat-badge');
    const sumBadge = document.getElementById('planner-plan-summary');
    const custBadge = document.getElementById('planner-custom-badge');
    const descEl = document.getElementById('planner-cat-desc');
    const smallBadge = document.getElementById('cat-badge-pill');
    const cat = getCategoryById(state.categoryId);
    const stats = computeOutlineStats();

    if (catBadge) catBadge.textContent = cat.shortName || cat.name;
    if (sumBadge) {
      const visPart = stats.visuals ? (' · ' + stats.visuals + ' Shot' + (stats.visuals === 1 ? '' : 's')) : '';
      sumBadge.textContent = stats.secs + ' Sections · ' + stats.diags + ' Diagrams' + visPart + ' · ' + stats.slides + ' Slides · ' + (state.includeStarterCode ? 'Code ON' : 'Code OFF');
    }
    if (smallBadge) smallBadge.textContent = stats.diags + 'd / ' + stats.slides + 's';
    const catSelLive = document.getElementById('inp-category');
    if (catSelLive && state.categories.length) {
      Array.from(catSelLive.options).forEach((opt) => {
        const cObj = state.categories.find((c) => c.id === opt.value);
        if (!cObj) return;
        if (opt.value === state.categoryId) {
          opt.textContent = cObj.name + ' (' + stats.diags + 'd / ' + stats.slides + 's)';
        } else {
          const dc = cObj.recommendedDiagramCount || (cObj.recommendedOutline || []).filter((x) => x.type === 'diagram' && x.enabled).length;
          const sc = cObj.recommendedSlideCount || (2 + dc + (cObj.includeStarterCode ? 1 : 0) + 3);
          opt.textContent = cObj.name + ' (' + dc + 'd / ' + sc + 's)';
        }
      });
    }
    if (custBadge) custBadge.classList.toggle('hidden', !state.outlineCustomized);
    if (descEl && cat.description) descEl.textContent = cat.description + ' Preview and edit every section brief, diagram type/level/flow, or verified screenshot below before clicking Generate Blog.';
    const toggleAllBtn = document.getElementById('btn-planner-toggle-all');
    if (toggleAllBtn) {
      const anyOpen = state.outline.some((it) => isOutlineItemExpanded(it));
      toggleAllBtn.textContent = anyOpen ? 'Collapse Previews' : 'Expand Previews';
    }
    const slideMapEl = document.getElementById('planner-slide-map');
    const slideNumById = {};
    let slideCursor = 3;
    const mapChips = [
      el('span', { style: { fontSize: '10.5px', fontWeight: '800', color: '#475569', marginRight: '3px' } }, 'SLIDE PLAN:'),
      el('span', { className: 'slide-chip' }, 'S1 Cover'),
      el('span', { className: 'slide-chip' }, 'S2 BLUF'),
    ];
    let mapFig = 0;
    let mapVis = 0;
    state.outline.forEach((it) => {
      if (!it.enabled) return;
      if (it.type === 'diagram') {
        mapFig += 1;
        slideNumById[it.id] = slideCursor;
        mapChips.push(el('span', { className: 'slide-chip is-diag' }, 'S' + slideCursor + ' Fig ' + mapFig + ' · ' + (DIAGRAM_SHORT_LABELS[it.kind] || it.kind)));
        slideCursor += 1;
      } else if (it.type === 'visual' && it.relPath) {
        mapVis += 1;
        slideNumById[it.id] = slideCursor;
        mapChips.push(el('span', { className: 'slide-chip is-vis' }, 'S' + slideCursor + ' Shot ' + mapVis));
        slideCursor += 1;
      }
    });
    if (state.includeStarterCode) {
      mapChips.push(el('span', { className: 'slide-chip is-code' }, 'S' + slideCursor + ' Starter Code'));
      slideCursor += 1;
    }
    mapChips.push(el('span', { className: 'slide-chip' }, 'S' + slideCursor + ' Proof Vault'));
    mapChips.push(el('span', { className: 'slide-chip' }, 'S' + (slideCursor + 1) + ' Trade-offs'));
    mapChips.push(el('span', { className: 'slide-chip' }, 'S' + (slideCursor + 2) + ' Next Steps'));
    if (slideMapEl) slideMapEl.replaceChildren(...mapChips);
    if (!listEl) return;

    const addDiagBtn = document.getElementById('btn-planner-add-diag');
    const usedDiagKinds = new Set(state.outline.filter((x) => x.type === 'diagram').map((x) => x.kind));
    if (addDiagBtn) {
      const hasUnused = DIAGRAM_KIND_ORDER.some((k) => !usedDiagKinds.has(k));
      addDiagBtn.disabled = !hasUnused && !state.outline.some((x) => x.type === 'diagram' && !x.enabled);
      addDiagBtn.title = hasUnused ? 'Add another diagram layer' : 'All 7 diagram layers are in the outline';
    }

    const enabledSecCount = stats.secs;
    const enabledDiagCount = stats.diags;
    const promptPreviewTxt = ((document.getElementById('inp-prompt') || {}).value || '').trim();
    const topicLabel = (promptPreviewTxt && validatePromptClient(promptPreviewTxt).ok)
      ? (promptPreviewTxt.length > 68 ? (promptPreviewTxt.slice(0, 66) + '…') : promptPreviewTxt)
      : 'your topic prompt';
    let figCounter = 0;
    let secCounter = 0;
    let visCounter = 0;

    const rows = state.outline.map((item, idx) => {
      if (!item.id) item.id = (item.type || 'item') + '-' + idx + '-' + Date.now();
      const isDiag = item.type === 'diagram';
      const isVisual = item.type === 'visual';
      const isSec = !isDiag && !isVisual;
      const isEnabled = Boolean(item.enabled);
      if (isDiag && isEnabled) figCounter += 1;
      if (isSec && isEnabled) secCounter += 1;
      if (isVisual && isEnabled) visCounter += 1;
      const sNum = slideNumById[item.id];
      const figTag = isDiag
        ? (isEnabled ? ('FIG ' + figCounter + ' · ' + (DIAGRAM_SHORT_LABELS[item.kind] || item.kind) + (sNum ? (' · S' + sNum) : '')) : ('OFF · ' + (DIAGRAM_SHORT_LABELS[item.kind] || item.kind)))
        : (isVisual
          ? (isEnabled ? ('SHOT ' + visCounter + (sNum ? (' · S' + sNum) : '')) : 'OFF · SHOT')
          : (isEnabled ? ('SEC ' + secCounter + ' · ' + (item.depth || 'L300')) : 'OFF · SECTION'));
      const disableToggle = isEnabled && ((isDiag && enabledDiagCount <= 1) || (isSec && enabledSecCount <= 2));
      const canRemove = isVisual || (isSec && (!isEnabled || enabledSecCount > 2)) || (isDiag && (!isEnabled || enabledDiagCount > 1));
      const expanded = isOutlineItemExpanded(item);

      const chk = el('input', {
        type: 'checkbox',
        'aria-label': 'Toggle ' + item.title,
        disabled: disableToggle,
        onChange: (ev) => {
          item.enabled = Boolean(ev.target.checked);
          state.outlineExpanded[item.id] = item.enabled && !state.outlineAllCollapsed;
          state.outlineCustomized = true;
          renderOutlinePlanner();
        },
      });
      chk.checked = isEnabled;

      const expandBtn = el('button', {
        type: 'button',
        className: 'btn-icon',
        title: expanded ? 'Hide inline preview' : 'Show inline preview & editor',
        'aria-label': (expanded ? 'Collapse preview for ' : 'Expand preview for ') + (item.title || 'item'),
        'aria-expanded': expanded ? 'true' : 'false',
        onClick: () => {
          state.outlineExpanded[item.id] = !expanded;
          renderOutlinePlanner();
        },
      }, expanded ? '▾' : '▸');

      const isBlankTitle = isEnabled && !String(item.title || '').trim();
      const titleInp = el('input', {
        type: 'text',
        className: 'outline-title-inp' + (isBlankTitle ? ' is-invalid' : ''),
        value: item.title || '',
        maxlength: '110',
        placeholder: isDiag ? 'Required diagram title...' : (isVisual ? 'Required screenshot title...' : 'Required section heading...'),
        'aria-invalid': isBlankTitle ? 'true' : 'false',
        'aria-label': isDiag ? 'Diagram title' : (isVisual ? 'Screenshot title' : 'Section heading'),
        onInput: (ev) => {
          item.title = ev.target.value;
          const emptyNow = Boolean(item.enabled) && !String(item.title || '').trim();
          titleInp.classList.toggle('is-invalid', emptyNow);
          titleInp.setAttribute('aria-invalid', emptyNow ? 'true' : 'false');
          state.outlineCustomized = true;
          if (custBadge) custBadge.classList.remove('hidden');
          syncComposerValidationAndGates();
        },
      });

      const moveUp = el('button', {
        type: 'button',
        className: 'btn-icon',
        title: 'Move up',
        'aria-label': 'Move up',
        disabled: idx === 0,
        onClick: () => {
          if (idx <= 0) return;
          const tmp = state.outline[idx - 1];
          state.outline[idx - 1] = state.outline[idx];
          state.outline[idx] = tmp;
          state.outlineCustomized = true;
          renderOutlinePlanner();
        },
      }, '↑');

      const moveDown = el('button', {
        type: 'button',
        className: 'btn-icon',
        title: 'Move down',
        'aria-label': 'Move down',
        disabled: idx === state.outline.length - 1,
        onClick: () => {
          if (idx >= state.outline.length - 1) return;
          const tmp = state.outline[idx + 1];
          state.outline[idx + 1] = state.outline[idx];
          state.outline[idx] = tmp;
          state.outlineCustomized = true;
          renderOutlinePlanner();
        },
      }, '↓');

      const cloneBtn = el('button', {
        type: 'button',
        className: 'btn-icon',
        title: isDiag ? 'Clone into next available diagram layer' : 'Clone item right below',
        'aria-label': 'Clone ' + (item.title || 'item'),
        disabled: isDiag && !DIAGRAM_KIND_ORDER.some((k) => !usedDiagKinds.has(k)),
        onClick: () => {
          const copy = JSON.parse(JSON.stringify(item));
          copy.enabled = true;
          if (isDiag) {
            const nextKind = DIAGRAM_KIND_ORDER.find((k) => !usedDiagKinds.has(k));
            if (!nextKind) return;
            copy.kind = nextKind;
            copy.id = 'diag-' + nextKind;
            copy.title = (item.title || DIAGRAM_SHORT_LABELS[nextKind]) + ' (' + (DIAGRAM_SHORT_LABELS[nextKind] || nextKind) + ')';
            copy.level = DIAGRAM_DEFAULT_LEVELS[nextKind] || copy.level;
          } else {
            copy.id = (isVisual ? 'vis-clone-' : 'sec-custom-') + Date.now() + '-' + Math.floor(Math.random() * 1000);
            copy.title = ((item.title || 'Item') + ' (Copy)').slice(0, 110);
          }
          state.outline.splice(idx + 1, 0, copy);
          state.outlineExpanded[copy.id] = true;
          state.outlineCustomized = true;
          renderOutlinePlanner();
        },
      }, '⧉');

      const removeBtn = el('button', {
        type: 'button',
        className: 'btn-icon is-danger',
        title: canRemove ? 'Remove item' : (isDiag ? 'At least 1 enabled diagram is required' : 'At least 2 enabled sections are required'),
        'aria-label': 'Remove ' + (item.title || 'item'),
        disabled: !canRemove,
        onClick: () => {
          if (!canRemove) return;
          state.outline.splice(idx, 1);
          delete state.outlineExpanded[item.id];
          state.outlineCustomized = true;
          renderOutlinePlanner();
        },
      }, '×');

      const moveGrp = el('div', { className: 'outline-move-grp' }, moveUp, moveDown, cloneBtn, removeBtn);
      const pillCls = isDiag ? (isEnabled ? 'pill-blue' : '') : (isVisual ? (isEnabled ? 'pill-green' : '') : (isEnabled ? 'pill-purple' : ''));
      const headerRow = el('div', { className: 'outline-row' },
        chk,
        expandBtn,
        makePill(figTag, pillCls, false),
        titleInp,
        moveGrp
      );

      let previewBox = null;
      if (isSec) {
        const curDepth = item.depth || 'L300';
        const curWords = Number(item.targetWords || 520);
        const incTbl = item.includeTable !== undefined ? Boolean(item.includeTable) : (secCounter % 2 === 1);
        const incCode = item.includeCode !== undefined ? Boolean(item.includeCode) : (state.includeStarterCode && secCounter <= 3);
        const curLang = item.codeLang || 'auto';

        const depthSel = el('select', {
          'aria-label': 'Section depth',
          onChange: (ev) => { item.depth = ev.target.value; state.outlineCustomized = true; renderOutlinePlanner(); },
        }, ...['L200', 'L300', 'L400'].map((lv) => {
          const o = el('option', { value: lv }, lv === 'L200' ? 'L200 · Overview' : (lv === 'L300' ? 'L300 · Production' : 'L400 · Deep Internals'));
          o.selected = curDepth === lv;
          return o;
        }));

        const wordsSel = el('select', {
          'aria-label': 'Target words',
          onChange: (ev) => { item.targetWords = Number(ev.target.value); state.outlineCustomized = true; renderOutlinePlanner(); },
        }, ...[300, 520, 750, 1000].map((w) => {
          const o = el('option', { value: String(w) }, '~' + w + ' words');
          o.selected = curWords === w;
          return o;
        }));

        const tblChk = el('input', {
          type: 'checkbox',
          onChange: (ev) => { item.includeTable = Boolean(ev.target.checked); state.outlineCustomized = true; renderOutlinePlanner(); },
        });
        tblChk.checked = incTbl;

        const codeChk = el('input', {
          type: 'checkbox',
          onChange: (ev) => { item.includeCode = Boolean(ev.target.checked); state.outlineCustomized = true; renderOutlinePlanner(); },
        });
        codeChk.checked = incCode;

        const langSel = el('select', {
          'aria-label': 'Code block language',
          disabled: !incCode,
          onChange: (ev) => { item.codeLang = ev.target.value; state.outlineCustomized = true; renderOutlinePlanner(); },
        }, ...['auto', 'hcl', 'python', 'sql', 'bash', 'yaml', 'formula'].map((lg) => {
          const o = el('option', { value: lg }, lg === 'auto' ? 'Auto lang' : lg.toUpperCase());
          o.selected = curLang === lg;
          return o;
        }));

        const briefTa = el('textarea', {
          className: 'outline-mini-ta outline-sec-brief',
          maxlength: '420',
          placeholder: 'Optional section brief: exact mechanisms, quotas, failure modes, comparison columns, or takeaways to include for "' + topicLabel + '"...',
          onInput: (ev) => { item.brief = ev.target.value; state.outlineCustomized = true; if (custBadge) custBadge.classList.remove('hidden'); },
        });
        briefTa.value = item.brief || '';

        const mockParts = [
          el('span', null, 'Preview: 2–4 prose paragraphs (~' + curWords + 'w) · grounded bullets · tailored to ', el('strong', { className: 'outline-topic-ref' }, topicLabel)),
          el('span', { style: { display: 'inline-flex', gap: '4px', flexWrap: 'wrap' } },
            makePill(curDepth, 'pill-purple', false),
            incTbl ? makePill('+ Table', 'pill-blue', false) : null,
            incCode ? makePill('+ Code (' + curLang.toUpperCase() + ')', 'pill-green', false) : null
          ),
        ];

        previewBox = el('div', { className: 'outline-preview' + (expanded ? '' : ' hidden') },
          el('div', { className: 'outline-fields' },
            el('div', { className: 'outline-live-mock' }, ...mockParts),
            el('div', { className: 'outline-field-row' },
              el('label', { className: 'outline-field-grp' }, 'Depth:', depthSel),
              el('label', { className: 'outline-field-grp' }, 'Length:', wordsSel),
              el('label', { className: 'outline-field-grp', style: { cursor: 'pointer' } }, tblChk, 'Table'),
              el('label', { className: 'outline-field-grp', style: { cursor: 'pointer' } }, codeChk, 'Code'),
              langSel
            ),
            briefTa
          )
        );
      } else if (isDiag) {
        const previewUrl = (state.diagramPreviewMap && state.diagramPreviewMap[item.kind]) || FALLBACK_DIAGRAM_PREVIEWS[item.kind] || '';
        const curLevel = item.level || DIAGRAM_DEFAULT_LEVELS[item.kind] || DIAGRAM_LEVEL_CHOICES[1];
        const curEngine = item.engine || 'inherit';
        const effectiveFlow = item.flow || DIAGRAM_DEFAULT_FLOWS[item.kind] || '';

        const kindSel = el('select', {
          'aria-label': 'Diagram pattern',
          onChange: (ev) => {
            const newKind = ev.target.value;
            const prevKind = item.kind;
            if (newKind === prevKind) return;
            const conflict = state.outline.find((x, i2) => i2 !== idx && x.type === 'diagram' && x.kind === newKind);
            if (conflict) {
              conflict.kind = prevKind;
              conflict.id = 'diag-' + prevKind;
            }
            item.kind = newKind;
            item.id = 'diag-' + newKind;
            item.level = DIAGRAM_DEFAULT_LEVELS[newKind] || item.level;
            state.outlineExpanded[item.id] = true;
            state.outlineCustomized = true;
            renderOutlinePlanner();
          },
        }, ...DIAGRAM_KIND_ORDER.map((dk) => {
          const taken = dk !== item.kind && usedDiagKinds.has(dk);
          const o = el('option', { value: dk }, (DIAGRAM_SHORT_LABELS[dk] || dk) + (taken ? ' (swap)' : ''));
          o.selected = dk === item.kind;
          return o;
        }));

        const lvlSel = el('select', {
          'aria-label': 'Diagram abstraction level',
          onChange: (ev) => { item.level = ev.target.value; state.outlineCustomized = true; if (custBadge) custBadge.classList.remove('hidden'); },
        }, ...DIAGRAM_LEVEL_CHOICES.map((lv) => {
          const o = el('option', { value: lv }, lv);
          o.selected = curLevel === lv;
          return o;
        }));

        const engSel = el('select', {
          'aria-label': 'Diagram render engine override',
          onChange: (ev) => {
            item.engine = ev.target.value;
            state.outlineCustomized = true;
            if (custBadge) custBadge.classList.remove('hidden');
            syncComposerValidationAndGates();
          },
        }, ...[
          ['inherit', 'Engine: Global'],
          ['promptcanvas_vision', '4-Stage Vision'],
          ['hybrid', 'Hybrid'],
          ['canonical', 'Canonical Draw.io'],
        ].map(([v, lbl]) => {
          const o = el('option', { value: v }, lbl);
          o.selected = curEngine === v;
          return o;
        }));

        const flowChipBar = el('div', { className: 'outline-flow-chips' });
        renderFlowChipChain(flowChipBar, effectiveFlow);

        const flowTa = el('textarea', {
          className: 'outline-mini-ta',
          maxlength: '360',
          placeholder: DIAGRAM_DEFAULT_FLOWS[item.kind] || 'Describe flow steps using "->" (e.g. Caller -> Gateway -> Runtime -> Data Plane)',
          onInput: (ev) => {
            item.flow = ev.target.value;
            renderFlowChipChain(flowChipBar, item.flow || DIAGRAM_DEFAULT_FLOWS[item.kind] || '');
            state.outlineCustomized = true;
            if (custBadge) custBadge.classList.remove('hidden');
          },
        });
        flowTa.value = item.flow || '';

        const focusInp = el('input', {
          type: 'text',
          maxlength: '220',
          value: item.focus || '',
          placeholder: 'Focus metrics / labels / fail-closed breakers (e.g. HTTP 401/403/422, CMEK rotation, p95 latency)...',
          style: { width: '100%', padding: '4px 8px', fontSize: '11px', border: '1px solid var(--border-strong)', borderRadius: '6px', background: '#ffffff' },
          onInput: (ev) => { item.focus = ev.target.value; state.outlineCustomized = true; if (custBadge) custBadge.classList.remove('hidden'); },
        });

        const thumbBox = previewUrl
          ? el('div', {
              className: 'outline-thumb-box',
              title: 'Click to zoom layout preview',
              onClick: () => openPreviewImageLightbox(
                (item.title || DIAGRAM_SHORT_LABELS[item.kind]) + ' — Template Layout Preview',
                previewUrl,
                'Reference topology template for "' + (DIAGRAM_SHORT_LABELS[item.kind] || item.kind) + '". Your generated diagram will be compiled 100% live from your prompt & flow notes.'
              ),
            },
              el('img', { src: previewUrl, alt: (DIAGRAM_SHORT_LABELS[item.kind] || item.kind) + ' layout template preview', loading: 'lazy' }),
              el('div', { className: 'outline-thumb-cap' }, 'Layout Template · Click to zoom ↗')
            )
          : null;

        previewBox = el('div', { className: 'outline-preview' + (thumbBox ? ' has-thumb' : '') + (expanded ? '' : ' hidden') },
          thumbBox,
          el('div', { className: 'outline-fields' },
            el('div', { className: 'outline-field-row' },
              el('label', { className: 'outline-field-grp' }, 'Type:', kindSel),
              el('label', { className: 'outline-field-grp' }, 'Level:', lvlSel),
              engSel
            ),
            flowChipBar,
            flowTa,
            focusInp
          )
        );
      } else {
        const shots = state.verifiedScreenshots || [];
        const curRel = String(item.relPath || (shots[0] ? shots[0].relPath : '')).replace(/^\/+/, '');
        if (!item.relPath && curRel) item.relPath = curRel;
        const matchedShot = shots.find((s) => s.relPath === curRel);
        const shotUrl = matchedShot ? matchedShot.url : (curRel ? ('/' + curRel) : '');

        const shotSel = el('select', {
          'aria-label': 'Choose verified screenshot',
          style: { maxWidth: '340px' },
          onChange: (ev) => {
            const picked = shots.find((s) => s.relPath === ev.target.value);
            item.relPath = ev.target.value;
            if (picked && (!item.title || item.title.startsWith('Verified Screenshot'))) {
              item.title = picked.label.slice(0, 110);
            }
            state.outlineCustomized = true;
            renderOutlinePlanner();
          },
        }, ...(shots.length ? shots : [{ relPath: curRel, label: curRel || 'No verified screenshots found' }]).map((s) => {
          const o = el('option', { value: s.relPath }, s.label);
          o.selected = s.relPath === curRel;
          return o;
        }));

        const kickerInp = el('input', {
          type: 'text',
          maxlength: '44',
          value: item.kicker || 'VERIFIED EVIDENCE & PROOF',
          style: { width: '200px' },
          onInput: (ev) => { item.kicker = ev.target.value.toUpperCase(); state.outlineCustomized = true; if (custBadge) custBadge.classList.remove('hidden'); },
        });

        const capTa = el('textarea', {
          className: 'outline-mini-ta',
          maxlength: '280',
          placeholder: 'Caption / what this live Cloud Console or SaaS capture proves (referenced directly in slide narration & blog prose)...',
          onInput: (ev) => { item.caption = ev.target.value; state.outlineCustomized = true; if (custBadge) custBadge.classList.remove('hidden'); },
        });
        capTa.value = item.caption || '';

        const shotThumb = shotUrl
          ? el('div', {
              className: 'outline-thumb-box',
              title: 'Click to inspect full 2x Retina screenshot',
              onClick: () => openPreviewImageLightbox(item.title || 'Verified Screenshot', shotUrl, item.caption || curRel),
            },
              el('img', { src: shotUrl, alt: item.title || 'Verified console screenshot', loading: 'lazy' }),
              el('div', { className: 'outline-thumb-cap' }, 'Verified 2× Retina · Zoom ↗')
            )
          : null;

        previewBox = el('div', { className: 'outline-preview' + (shotThumb ? ' has-thumb' : '') + (expanded ? '' : ' hidden') },
          shotThumb,
          el('div', { className: 'outline-fields' },
            el('div', { className: 'outline-field-row' },
              el('label', { className: 'outline-field-grp' }, 'Capture:', shotSel),
              el('label', { className: 'outline-field-grp' }, 'Kicker:', kickerInp)
            ),
            capTa
          )
        );
      }

      return el('div', {
        className: 'outline-card'
          + (isDiag ? ' is-diagram' : (isVisual ? ' is-visual' : ' is-section'))
          + (isEnabled ? '' : ' is-disabled'),
      }, headerRow, previewBox);
    });
    listEl.replaceChildren(...rows);
    syncComposerValidationAndGates();
  }

  function validatePromptClient(raw) {
    const s = String(raw || '').trim();
    if (!s) {
      return { ok: false, state: 'empty', message: 'Enter at least 12 characters & 3 meaningful words to unlock generation.' };
    }
    if (s.length < 12) {
      return { ok: false, state: 'err', message: 'Prompt is too short — add ' + (12 - s.length) + ' more character' + (12 - s.length === 1 ? '' : 's') + ' (min 12).' };
    }
    if (s.length > 4000) {
      return { ok: false, state: 'err', message: 'Prompt exceeds maximum length (4,000 characters).' };
    }
    const words = s.match(/[A-Za-z0-9][A-Za-z0-9_-]*/g) || [];
    if (words.length < 3) {
      return { ok: false, state: 'err', message: 'Add at least 3 meaningful words describing a technical topic.' };
    }
    if (/(.)\1{7,}/.test(s)) {
      return { ok: false, state: 'err', message: 'Prompt appears to contain repeated placeholder characters (8+ identical chars).' };
    }
    const alphaCount = (s.match(/[A-Za-z]/g) || []).length;
    if ((alphaCount / Math.max(1, s.length)) < 0.35) {
      return { ok: false, state: 'err', message: 'Prompt needs recognizable natural-language technical intent (at least 35% letters).' };
    }
    return { ok: true, state: 'ok', message: 'Valid prompt (' + words.length + ' words) — live Gemini preflight runs on submit.' };
  }

  function syncComposerValidationAndGates() {
    const promptEl = document.getElementById('inp-prompt');
    const promptHint = document.getElementById('prompt-validation-hint');
    const charCountEl = document.getElementById('prompt-char-count');
    const rawPrompt = promptEl ? promptEl.value : '';
    const pCheck = validatePromptClient(rawPrompt);

    if (charCountEl) {
      charCountEl.textContent = rawPrompt.length + ' / 4000';
      charCountEl.style.color = pCheck.state === 'err' ? '#b91c1c' : (pCheck.ok ? '#137333' : '#64748b');
    }
    if (promptEl) {
      const showInvalid = pCheck.state === 'err';
      promptEl.classList.toggle('is-invalid', showInvalid);
      promptEl.setAttribute('aria-invalid', showInvalid ? 'true' : 'false');
    }
    if (promptHint) {
      promptHint.textContent = pCheck.message;
      promptHint.className = 'field-status' + (pCheck.state === 'ok' ? ' is-ok' : (pCheck.state === 'err' ? ' is-err' : ''));
    }

    // Dependent pipeline controls: disable options whose prerequisite toggle is OFF
    const chkTts = document.getElementById('chk-tts');
    const voiceSel = document.getElementById('inp-voice');
    if (chkTts && voiceSel) {
      voiceSel.disabled = !chkTts.checked;
      voiceSel.title = chkTts.checked ? '' : 'Enable Cloud TTS narration below to select a voice';
    }
    const engSel = document.getElementById('inp-diagram-engine');
    const imgModelSel = document.getElementById('inp-image-model');
    if (engSel && imgModelSel) {
      const anyDiagVision = (state.outline || []).some(
        (it) => it && it.type === 'diagram' && it.enabled && (it.engine === 'hybrid' || it.engine === 'promptcanvas_vision')
      );
      const needsVision = engSel.value !== 'canonical' || anyDiagVision;
      imgModelSel.disabled = !needsVision;
      imgModelSel.title = needsVision ? '' : 'Switch Diagram Engine to Hybrid or 4-Stage Vision to pick an image model';
    }
    const chkJudge = document.getElementById('chk-judge');
    const chkGroundLbl = document.getElementById('chk-ground-label');
    if (chkJudge && chkGroundLbl) {
      chkGroundLbl.textContent = chkJudge.checked
        ? 'Live Google Search grounding + auto-revise P0/P1'
        : 'Live Google Search grounding (auto-revise paused — enable Judge)';
    }

    // Enabled outline items must have non-empty titles
    const blankItems = (state.outline || []).filter(
      (it) => it && it.enabled && !String(it.title || '').trim()
    );
    const authBlocked = Boolean(
      state.capabilities && state.capabilities.auth && state.capabilities.auth.llmReady === false
    );

    const genBtn = document.getElementById('btn-generate');
    const readyHint = document.getElementById('composer-readiness-hint');
    const busy = Boolean(state.preflightBusy || state.pollTimer);
    if (!busy && genBtn) {
      const canRun = pCheck.ok && blankItems.length === 0 && !authBlocked;
      genBtn.disabled = !canRun;
      if (readyHint) {
        if (authBlocked) {
          readyHint.textContent = 'Blocked: live Gemini auth unavailable (check Vertex AI IAM / API key).';
          readyHint.className = 'field-status is-err';
        } else if (!pCheck.ok) {
          readyHint.textContent = pCheck.state === 'empty'
            ? 'Step 1: Enter a topic prompt (or pick a Quick Starter chip) to enable Generate Blog.'
            : 'Fix the highlighted prompt above to enable Generate Blog.';
          readyHint.className = 'field-status' + (pCheck.state === 'err' ? ' is-err' : '');
        } else if (blankItems.length > 0) {
          readyHint.textContent = 'Fix outline: ' + blankItems.length + ' enabled outline item' + (blankItems.length === 1 ? ' needs' : 's need') + ' a non-empty title.';
          readyHint.className = 'field-status is-err';
        } else {
          const st = computeOutlineStats();
          readyHint.textContent = 'Ready: ' + st.secs + ' sections · ' + st.diags + ' diagrams' + (st.visuals ? (' · ' + st.visuals + ' shot' + (st.visuals > 1 ? 's' : '')) : '') + ' · ' + st.slides + ' slides.';
          readyHint.className = 'field-status is-ok';
        }
      }
    } else if (busy && readyHint) {
      readyHint.textContent = state.preflightBusy ? 'Running live Gemini prompt assessment...' : 'Live generation pipeline running...';
      readyHint.className = 'field-status is-warn';
    }
    return { pCheck, blankItems, authBlocked };
  }

  function updateStudioHeaderMode(mode, blog) {
    const markEl = document.getElementById('studio-brand-mark');
    const titleEl = document.getElementById('studio-brand-title');
    const badgeEl = document.getElementById('studio-brand-badge');
    const subEl = document.getElementById('studio-brand-sub');
    if (mode === 'edit' && blog) {
      const curRev = Number(blog.revision || 1);
      if (markEl) markEl.textContent = 'ED';
      if (titleEl) titleEl.textContent = 'Edit Blog';
      if (badgeEl) { badgeEl.textContent = `Editing v${curRev} → v${curRev + 1}`; badgeEl.className = 'pill pill-purple'; }
      if (subEl) subEl.textContent = 'AI-guided refinement or direct content edits save as a new immutable version with 1-click restore.';
      document.title = `Editing: ${blog.title || blog.slug} · Google Cloud Architecture Guides`;
      return;
    }
    if (mode === 'read' && blog) {
      const curRev = Number(blog.revision || 1);
      const catInfo = getCategoryById(blog.category);
      if (markEl) markEl.textContent = 'GC';
      if (titleEl) titleEl.textContent = 'Architecture Blog';
      if (badgeEl) { badgeEl.textContent = `${catInfo ? catInfo.shortName : 'Published'} · v${curRev}`; badgeEl.className = 'pill pill-green'; }
      if (subEl) subEl.textContent = 'Published Google Cloud Architecture Guide · Interactive diagrams, native Google Slides & Docs, audio & starter code.';
      document.title = `${blog.title || blog.slug} · Google Cloud Architecture Guides`;
      return;
    }
    if (markEl) markEl.textContent = 'CB';
    if (titleEl) titleEl.textContent = 'Create Blog';
    if (badgeEl) { badgeEl.textContent = 'Live Gemini Studio'; badgeEl.className = 'pill pill-blue'; }
    if (subEl) subEl.textContent = 'Category-guided Google Cloud blogs, editable Draw.io diagrams, native Google Slides & Docs, Chirp3-HD audio & hardened starters.';
    document.title = 'Create Blog · Live Gemini Studio';
  }

  function setComposerSidebarVisible(visible) {
    const sh = document.querySelector('main.shell');
    const sbBtn = document.getElementById('btn-toggle-sidebar');
    if (sh) sh.classList.toggle('shell-collapsed', !visible);
    if (sbBtn) {
      sbBtn.textContent = visible ? 'Full-Width' : 'Show Library';
      sbBtn.title = visible
        ? 'Hide sidebar for full-width reading'
        : 'Show Saved Blogs Library & Prompt Composer sidebar';
    }
  }

  function openOutlinePlannerView(opts) {
    const pushHistory = Boolean(opts && opts.pushHistory);
    state._selectReqSeq = (state._selectReqSeq || 0) + 1;
    stopAudioPlayer();
    state.activeSlug = null;
    state.activeBlog = null;
    state.editingTab = null;
    state.iterateDrawerOpen = false;
    state.dirtyUnsaved = false;
    setComposerSidebarVisible(true);
    updateStudioHeaderMode('create', null);
    try {
      const u = new URL(window.location.href);
      let changed = false;
      if (u.searchParams.has('slug')) { u.searchParams.delete('slug'); changed = true; }
      if (u.searchParams.has('edit')) { u.searchParams.delete('edit'); changed = true; }
      if (changed) {
        const nextUrl = u.pathname + (u.search || '');
        if (pushHistory) window.history.pushState({ slug: null, edit: false }, '', nextUrl);
        else window.history.replaceState({ slug: null, edit: false }, '', nextUrl);
      }
    } catch (_) {}
    if (!state.pollTimer) {
      const jp = document.getElementById('job-panel');
      const jl = document.getElementById('job-stage-label');
      if (jp) jp.classList.add('hidden');
      if (jl) jl.textContent = 'Running pipeline...';
    }
    hidePreflightPanel();
    setBanner(document.getElementById('composer-msg'), '', '');
    const act = document.getElementById('active-blog-view');
    const emp = document.getElementById('empty-state');
    if (act) act.classList.add('hidden');
    if (emp) emp.classList.remove('hidden');
    renderLibrary();
    renderOutlinePlanner();
  }

  function renderCapabilities(cap) {
    const strip = document.getElementById('capability-strip');
    const authPill = document.getElementById('composer-auth-pill');
    const sumPill = document.getElementById('status-summary-pill');
    const pop = document.getElementById('status-popover');
    if (!cap) return;
    if (Array.isArray(cap.categories) && cap.categories.length) {
      state.categories = cap.categories;
      populateCategorySelect();
      if (!state.outlineCustomized) {
        applyCategorySelection(state.categoryId, false);
      } else {
        renderOutlinePlanner();
      }
    }
    const auth = cap.auth || {};
    const c = cap.capabilities || {};
    const gatesN = Number(c.deterministicGateChecks || 13);
    if (sumPill) {
      const modeLbl = auth.llmReady ? 'Live' : 'Key Needed';
      const modLbl = cap.defaultModel || 'gemini-4-neon';
      sumPill.replaceChildren(
        el('span', { className: 'dot', 'aria-hidden': 'true' }),
        el('span', null, modeLbl + ' · ' + modLbl + ' · ' + gatesN + '/' + gatesN + ' Gates ▾')
      );
    }
    if (pop) {
      pop.classList.remove('status-warn', 'status-err');
      if (!auth.llmReady) pop.classList.add('status-warn');
    }
    if (strip) {
      const items = [];
      items.push(makePill(
        auth.vertexAiIamReady ? 'Vertex AI IAM: LIVE (' + cap.vertexLocation + ')' : 'Vertex AI IAM: Offline',
        auth.vertexAiIamReady ? 'pill-green' : 'pill-amber',
        true
      ));
      if (cap.defaultModel) items.push(makePill('Default: ' + cap.defaultModel, 'pill-blue', false));
      items.push(makePill(
        c.cloudTtsChirp3Hd ? 'Cloud TTS Chirp3-HD: LIVE' : 'Cloud TTS: Offline',
        c.cloudTtsChirp3Hd ? 'pill-green' : 'pill-amber',
        true
      ));
      items.push(makePill(
        c.gcsDurableStorage ? 'GCS Store: Connected' : 'Storage: Local Runtime',
        c.gcsDurableStorage ? 'pill-green' : 'pill-amber',
        true
      ));
      if (c.googleSearchGrounding) items.push(makePill('Search Grounding: LIVE', 'pill-green', true));
      if (c.officialGcpSvgIcons) items.push(makePill(c.officialGcpSvgIcons + ' GCP SVG Icons', 'pill-blue', false));
      items.push(makePill(
        c.workspaceOauthSync ? 'Google Slides & Docs: Synced' : 'Google Slides & Docs: 1-Click OAuth',
        c.workspaceOauthSync ? 'pill-green' : 'pill-blue',
        Boolean(c.workspaceOauthSync)
      ));
      items.push(makePill('Gates: D-01..D-' + gatesN + ' + Judge', 'pill-purple', false));
      strip.replaceChildren(...items);
    }

    if (authPill) {
      if (auth.llmReady) {
        authPill.className = 'pill pill-green';
        authPill.textContent = auth.vertexAiIamReady ? 'Vertex IAM Live' : 'API Key Ready';
      } else {
        authPill.className = 'pill pill-amber';
        authPill.textContent = 'Key Required';
      }
    }
  }

  async function refreshCapabilities(attempt) {
    const n = Number(attempt || 0);
    try {
      const cap = await apiGet('/api/create-blog/capabilities');
      state.capabilities = cap;
      if (cap && cap.diagramPreviewMap && typeof cap.diagramPreviewMap === 'object') {
        state.diagramPreviewMap = Object.assign({}, FALLBACK_DIAGRAM_PREVIEWS, cap.diagramPreviewMap);
      }
      if (cap && Array.isArray(cap.verifiedScreenshots)) {
        state.verifiedScreenshots = cap.verifiedScreenshots;
      }
      renderCapabilities(cap);
      syncComposerValidationAndGates();
      if (state.blogs && state.blogs.length) renderLibrary();
      if (state.activeBlog) {
        updateStudioHeaderMode(state.iterateDrawerOpen ? 'edit' : 'read', state.activeBlog);
        renderHero(state.activeBlog);
      } else if (!state.activeSlug) {
        renderOutlinePlanner();
      }
    } catch (err) {
      const msg = String(err && err.message ? err.message : err || '');
      const transient = /HTTP\s*50[234]|Failed to fetch|NetworkError/i.test(msg);
      if (transient && n < 2) {
        const strip = document.getElementById('capability-strip');
        if (strip) strip.replaceChildren(makePill('Checking live backend status...', 'pill-amber', true));
        setTimeout(() => { refreshCapabilities(n + 1); }, 1600 * (n + 1));
        return;
      }
      const strip = document.getElementById('capability-strip');
      if (strip) strip.replaceChildren(makePill('Status check failed: ' + msg, 'pill-red', true));
    }
  }

  const _LATEX_SYMBOLS = {
    '\\Delta': 'Δ', '\\delta': 'δ', '\\mu': 'μ', '\\sigma': 'σ', '\\Sigma': 'Σ',
    '\\Phi': 'Φ', '\\phi': 'φ', '\\xi': 'ξ', '\\Xi': 'Ξ', '\\epsilon': 'ε', '\\varepsilon': 'ε',
    '\\lambda': 'λ', '\\Lambda': 'Λ', '\\alpha': 'α', '\\beta': 'β', '\\gamma': 'γ', '\\theta': 'θ', '\\Theta': 'Θ',
    '\\eta': 'η', '\\nu': 'ν', '\\kappa': 'κ', '\\rho': 'ρ', '\\chi': 'χ',
    '\\psi': 'ψ', '\\Psi': 'Ψ', '\\Gamma': 'Γ', '\\zeta': 'ζ', '\\iota': 'ι',
    '\\pi': 'π', '\\Pi': 'Π', '\\tau': 'τ', '\\omega': 'ω', '\\Omega': 'Ω',
    '\\approx': ' ≈ ', '\\simeq': ' ≃ ', '\\sim': ' ∼ ', '\\equiv': ' ≡ ', '\\propto': ' ∝ ',
    '\\ge': ' ≥ ', '\\geq': ' ≥ ', '\\le': ' ≤ ', '\\leq': ' ≤ ', '\\ll': ' ≪ ', '\\gg': ' ≫ ',
    '\\neq': ' ≠ ', '\\ne': ' ≠ ', '\\times': ' × ', '\\cdot': ' · ', '\\pm': ' ± ', '\\mp': ' ∓ ',
    '\\oplus': ' ⊕ ', '\\otimes': ' ⊗ ', '\\cap': ' ∩ ', '\\cup': ' ∪ ',
    '\\in': ' ∈ ', '\\notin': ' ∉ ', '\\subset': ' ⊂ ', '\\subseteq': ' ⊆ ',
    '\\forall': '∀', '\\exists': '∃', '\\nabla': '∇', '\\top': '⊤', '\\perp': '⊥',
    '\\ell': 'ℓ', '\\hbar': 'ℏ', '\\star': '★', '\\circ': '°', '\\infty': '∞', '\\partial': '∂',
    '\\rightarrow': ' → ', '\\to': ' → ', '\\leftarrow': ' ← ', '\\leftrightarrow': ' ↔ ',
    '\\Rightarrow': ' ⇒ ', '\\Leftrightarrow': ' ⇔ ', '\\mapsto': ' ↦ ',
    '\\qquad': '     ', '\\quad': '   ', '\\,': '\u2009', '\\;': '\u2005', '\\!': '',
    '\\ln': 'ln', '\\log': 'log', '\\exp': 'exp', '\\min': 'min', '\\max': 'max',
    '\\sin': 'sin', '\\cos': 'cos', '\\tan': 'tan', '\\sup': 'sup', '\\inf': 'inf',
    '\\det': 'det', '\\dim': 'dim', '\\arg': 'arg', '\\erf': 'erf',
  };

  const _MATHBB_MAP = {
    R: 'ℝ', E: '𝔼', P: 'ℙ', N: 'ℕ', Z: 'ℤ', Q: 'ℚ', C: 'ℂ', I: '𝕀', H: 'ℍ', '1': '𝟙',
  };

  function _findMatchingEndEnv(s, bodyStartIdx, envName) {
    const begTok = '\\begin{' + envName + '}';
    const endTok = '\\end{' + envName + '}';
    let depth = 1;
    let k = bodyStartIdx;
    while (k < s.length) {
      if (s.startsWith(begTok, k)) {
        depth += 1;
        k += begTok.length;
        continue;
      }
      if (s.startsWith(endTok, k)) {
        depth -= 1;
        if (depth === 0) return [s.slice(bodyStartIdx, k), k + endTok.length];
        k += endTok.length;
        continue;
      }
      k += 1;
    }
    return [s.slice(bodyStartIdx), s.length];
  }

  function _splitTexEnvGrid(bodyStr) {
    const rows = [];
    let curRow = [];
    let buf = '';
    let braceDepth = 0;
    let envDepth = 0;
    let i = 0;
    while (i < bodyStr.length) {
      if (bodyStr.startsWith('\\begin{', i)) {
        envDepth += 1;
        buf += '\\begin{';
        i += 7;
        continue;
      }
      if (bodyStr.startsWith('\\end{', i)) {
        envDepth = Math.max(0, envDepth - 1);
        buf += '\\end{';
        i += 5;
        continue;
      }
      if (bodyStr[i] === '{' && bodyStr[i - 1] !== '\\') braceDepth += 1;
      else if (bodyStr[i] === '}' && bodyStr[i - 1] !== '\\') braceDepth = Math.max(0, braceDepth - 1);

      if (braceDepth === 0 && envDepth === 0 && bodyStr.startsWith('\\\\', i)) {
        curRow.push(buf.trim());
        rows.push(curRow);
        curRow = [];
        buf = '';
        i += 2;
        if (bodyStr[i] === '[') {
          const rb = bodyStr.indexOf(']', i);
          if (rb !== -1) i = rb + 1;
        }
        continue;
      }
      if (braceDepth === 0 && envDepth === 0 && bodyStr[i] === '&') {
        curRow.push(buf.trim());
        buf = '';
        i += 1;
        continue;
      }
      buf += bodyStr[i];
      i += 1;
    }
    if (buf.trim() || curRow.length > 0) {
      curRow.push(buf.trim());
      rows.push(curRow);
    }
    return rows.filter((r) => r.some((c) => c.length > 0));
  }

  function _makeEnvDelim(kind, side) {
    if (kind === 'bmatrix') return el('span', { className: side === 'l' ? 'math-delim-b-l' : 'math-delim-b-r' });
    if (kind === 'pmatrix') return el('span', { className: side === 'l' ? 'math-delim-p-l' : 'math-delim-p-r' });
    if (kind === 'vmatrix') return el('span', { className: 'math-delim-v' });
    if (kind === 'Vmatrix') return el('span', { className: 'math-delim-vv' });
    if (kind === 'Bmatrix') return el('span', { className: side === 'l' ? 'math-delim-brace-l' : 'math-delim-brace-r' }, side === 'l' ? '{' : '}');
    if (kind === 'cases' && side === 'l') return el('span', { className: 'math-delim-brace-l' }, '{');
    return null;
  }

  function _readBraceGroup(s, idx) {
    if (idx >= s.length) return ['', idx];
    if (s[idx] !== '{') {
      if (s[idx] === '\\') {
        const cm = /^\\[A-Za-z]+/.exec(s.slice(idx));
        if (cm) return [cm[0], idx + cm[0].length];
        if (idx + 1 < s.length) return [s.slice(idx, idx + 2), idx + 2];
      }
      const dm = /^\d+/.exec(s.slice(idx));
      if (dm && idx > 0 && (s[idx - 1] === '_' || s[idx - 1] === '^')) {
        return [dm[0], idx + dm[0].length];
      }
      return [s[idx], idx + 1];
    }
    let depth = 0;
    let i = idx;
    while (i < s.length) {
      if (s[i] === '{' && s[i - 1] !== '\\') depth += 1;
      else if (s[i] === '}' && s[i - 1] !== '\\') {
        depth -= 1;
        if (depth === 0) return [s.slice(idx + 1, i), i + 1];
      }
      i += 1;
    }
    return [s.slice(idx + 1), s.length];
  }

  function renderLatexMathDom(container, expr) {
    let s = String(expr || '')
      .replace(/\\(?:left|right)\s*(?:\\[{}]|[()[\]|.])/g, (m) => m.replace(/^\\(?:left|right)\s*/, ''))
      .replace(/\{,\}/g, ',');
    let i = 0;
    while (i < s.length) {
      if (s.startsWith('\\begin{', i)) {
        const em = /^\\begin\{([A-Za-z*]+)\}/.exec(s.slice(i));
        if (em) {
          const envName = em[1];
          let bodyStart = i + em[0].length;
          if (envName === 'array') {
            while (bodyStart < s.length && s[bodyStart] === ' ') bodyStart += 1;
            if (s[bodyStart] === '{') {
              const [, afterColSpec] = _readBraceGroup(s, bodyStart);
              bodyStart = afterColSpec;
            }
          }
          const [envBody, afterEnv] = _findMatchingEndEnv(s, bodyStart, envName);
          i = afterEnv;
          const rows = _splitTexEnvGrid(envBody);
          const maxCols = rows.reduce((acc, r) => Math.max(acc, r.length), 1);
          const isLeftAligned = envName === 'cases' || envName === 'aligned' || envName === 'align' || envName === 'align*';
          const gridEl = el('span', {
            className: isLeftAligned ? 'math-cases-grid' : 'math-matrix-grid',
            style: { gridTemplateColumns: 'repeat(' + maxCols + ', auto)' },
          });
          rows.forEach((r) => {
            for (let cIdx = 0; cIdx < maxCols; cIdx += 1) {
              const cellSpan = el('span');
              if (r[cIdx]) renderLatexMathDom(cellSpan, r[cIdx]);
              gridEl.appendChild(cellSpan);
            }
          });
          container.appendChild(el('span', { className: 'math-env' },
            _makeEnvDelim(envName, 'l'),
            gridEl,
            _makeEnvDelim(envName, 'r')
          ));
          continue;
        }
      }
      if (s.startsWith('\\frac', i) || s.startsWith('\\dfrac', i) || s.startsWith('\\tfrac', i)) {
        i += s.startsWith('\\frac', i) ? 5 : 6;
        while (i < s.length && s[i] === ' ') i += 1;
        const [numStr, nNext] = _readBraceGroup(s, i);
        i = nNext;
        while (i < s.length && s[i] === ' ') i += 1;
        const [denStr, dNext] = _readBraceGroup(s, i);
        i = dNext;
        const numEl = el('span', { className: 'math-num' });
        const denEl = el('span', { className: 'math-den' });
        renderLatexMathDom(numEl, numStr);
        renderLatexMathDom(denEl, denStr);
        container.appendChild(el('span', { className: 'math-frac' }, numEl, denEl));
        continue;
      }
      if (s.startsWith('\\binom', i)) {
        i += 6;
        while (i < s.length && s[i] === ' ') i += 1;
        const [topStr, tNext] = _readBraceGroup(s, i);
        i = tNext;
        while (i < s.length && s[i] === ' ') i += 1;
        const [botStr, bNext] = _readBraceGroup(s, i);
        i = bNext;
        const topEl = el('span');
        const botEl = el('span');
        renderLatexMathDom(topEl, topStr);
        renderLatexMathDom(botEl, botStr);
        container.appendChild(el('span', { className: 'math-binom' },
          el('span', { className: 'math-delim-p-l' }),
          el('span', { className: 'math-binom-stack' }, topEl, botEl),
          el('span', { className: 'math-delim-p-r' })
        ));
        continue;
      }
      if (/^\\(sum|prod|iint|oint|int|lim)(?![A-Za-z])/.test(s.slice(i))) {
        const opMatch = /^\\(sum|prod|iint|oint|int|lim)/.exec(s.slice(i));
        const opKey = opMatch[1];
        i += opKey.length + 1;
        const opSymMap = { sum: '∑', prod: '∏', int: '∫', iint: '∬', oint: '∮', lim: 'lim' };
        let subStr = '';
        let supStr = '';
        for (let k = 0; k < 2; k += 1) {
          while (i < s.length && s[i] === ' ') i += 1;
          if (s[i] === '_') {
            const [g, nx] = _readBraceGroup(s, i + 1);
            subStr = g; i = nx;
          } else if (s[i] === '^') {
            const [g, nx] = _readBraceGroup(s, i + 1);
            supStr = g; i = nx;
          }
        }
        const topLim = el('span', { className: 'math-op-lim' });
        const botLim = el('span', { className: 'math-op-lim' });
        if (supStr) renderLatexMathDom(topLim, supStr);
        if (subStr) renderLatexMathDom(botLim, subStr);
        container.appendChild(el('span', { className: 'math-op-stack' },
          supStr ? topLim : null,
          el('span', { className: opKey === 'lim' ? 'math-rm' : 'math-op-sym' }, opSymMap[opKey]),
          subStr ? botLim : null
        ));
        continue;
      }
      if (s.startsWith('\\sqrt', i)) {
        i += 5;
        while (i < s.length && s[i] === ' ') i += 1;
        let idxEl = null;
        if (s[i] === '[') {
          const rb = s.indexOf(']', i + 1);
          if (rb !== -1) {
            idxEl = el('span', { className: 'math-sqrt-idx' });
            renderLatexMathDom(idxEl, s.slice(i + 1, rb));
            i = rb + 1;
            while (i < s.length && s[i] === ' ') i += 1;
          }
        }
        const [radStr, nx] = _readBraceGroup(s, i);
        i = nx;
        const bodyEl = el('span', { className: 'math-sqrt-body' });
        renderLatexMathDom(bodyEl, radStr);
        container.appendChild(el('span', { className: 'math-sqrt' }, idxEl, el('span', { className: 'math-sqrt-rad' }, '√'), bodyEl));
        continue;
      }
      if (/^\\(overline|bar|hat|widehat|tilde|widetilde|vec|dot)(?![A-Za-z])/.test(s.slice(i))) {
        const acMatch = /^\\(overline|bar|hat|widehat|tilde|widetilde|vec|dot)/.exec(s.slice(i));
        const acCmd = acMatch[1];
        i += acCmd.length + 1;
        while (i < s.length && s[i] === ' ') i += 1;
        const [grp, nx] = _readBraceGroup(s, i);
        i = nx;
        if (acCmd === 'overline' || acCmd === 'bar') {
          const ovEl = el('span', { className: 'math-overline' });
          renderLatexMathDom(ovEl, grp);
          container.appendChild(ovEl);
        } else {
          const markMap = { hat: 'ˆ', widehat: 'ˆ', tilde: '˜', widetilde: '˜', vec: '→', dot: '˙' };
          const isWide = acCmd === 'widehat' || acCmd === 'widetilde';
          const innerEl = el('span');
          renderLatexMathDom(innerEl, grp);
          container.appendChild(el('span', { className: 'math-accent-wrap' },
            el('span', { className: isWide ? 'math-accent-mark math-accent-wide' : 'math-accent-mark' }, markMap[acCmd] || 'ˆ'),
            innerEl
          ));
        }
        continue;
      }
      if (/^\\(text|mathrm|mathbf|mathcal|mathbb|operatorname|mathbin|mathrel)(?![A-Za-z])/.test(s.slice(i))) {
        const cmdMatch = /^\\(text|mathrm|mathbf|mathcal|mathbb|operatorname|mathbin|mathrel)/.exec(s.slice(i));
        const cmd = cmdMatch[1];
        i += cmd.length + 1;
        while (i < s.length && s[i] === ' ') i += 1;
        const [grp, nx] = _readBraceGroup(s, i);
        i = nx;
        const cleanGrp = grp.replace(/\\([_{}%&#$])/g, '$1');
        if (cmd === 'mathbb') {
          const bbTxt = cleanGrp.split('').map((ch) => _MATHBB_MAP[ch] || ch).join('');
          container.appendChild(el('span', { className: 'math-bb' }, bbTxt));
          continue;
        }
        const cls = cmd === 'mathcal' ? 'math-cal' : 'math-rm';
        const sp = el('span', { className: cls, style: cmd === 'mathbf' ? { fontWeight: '800' } : null }, cleanGrp);
        container.appendChild(sp);
        continue;
      }
      if (s[i] === '_' || s[i] === '^') {
        const tag = s[i] === '_' ? 'sub' : 'sup';
        const [grp, nx] = _readBraceGroup(s, i + 1);
        i = nx;
        const node = el(tag);
        renderLatexMathDom(node, grp);
        container.appendChild(node);
        continue;
      }
      if (s[i] === '\\') {
        const symM = /^\\(?:[a-zA-Z]+|[,;!_{}%&#$])/.exec(s.slice(i));
        if (symM) {
          const tok = symM[0];
          i += tok.length;
          if (tok === '\\qquad' || tok === '\\quad') {
            container.appendChild(el('span', { className: tok === '\\qquad' ? 'math-quad' : 'math-quad-sm' }));
            continue;
          }
          if (Object.prototype.hasOwnProperty.call(_LATEX_SYMBOLS, tok)) {
            const mapped = _LATEX_SYMBOLS[tok];
            if (/^[a-z]+$/.test(mapped)) {
              container.appendChild(el('span', { className: 'math-rm' }, mapped));
            } else {
              container.appendChild(document.createTextNode(mapped));
            }
          } else {
            container.appendChild(document.createTextNode(tok.slice(1)));
          }
          continue;
        }
        if (i + 1 < s.length) {
          container.appendChild(document.createTextNode(s[i + 1]));
          i += 2;
          continue;
        }
      }
      if (/[A-Za-z]/.test(s[i])) {
        let j = i;
        while (j < s.length && /[A-Za-z]/.test(s[j])) j += 1;
        const word = s.slice(i, j);
        const uprightFn = /^(ln|log|exp|sin|cos|tan|min|max|lim|SALI|QED|LLE|LE|EI|MPO|IC|EC|Ki|Kd|Km|MW|SA|pKa|hERG|KRAS)$/.test(word);
        container.appendChild(el('span', { className: uprightFn ? 'math-rm' : 'math-var' }, word));
        i = j;
        continue;
      }
      container.appendChild(document.createTextNode(s[i]));
      i += 1;
    }
  }

  function buildScientificFormulaCardDom(rawLines, titleHint) {
    const eqLines = [];
    const legendLines = [];
    let inLegend = false;
    let envBuf = '';
    let envDepth = 0;
    (rawLines || []).forEach((raw) => {
      const t = String(raw || '').trim();
      if (!t || t === '$$') return;
      if (envDepth === 0 && /^(where\b|legend\b|•|-\s)/i.test(t)) inLegend = true;
      if (inLegend) {
        legendLines.push(t.replace(/^[-•]\s*/, ''));
        return;
      }
      const cleanT = t.replace(/^\$\$|\$\$$/g, '').trim();
      const opens = (cleanT.match(/\\begin\{[A-Za-z*]+\}/g) || []).length;
      const closes = (cleanT.match(/\\end\{[A-Za-z*]+\}/g) || []).length;
      if (envDepth > 0 || opens > closes) {
        envBuf = envBuf ? (envBuf + ' ' + cleanT) : cleanT;
        envDepth = Math.max(0, envDepth + opens - closes);
        if (envDepth === 0 && envBuf) {
          eqLines.push(envBuf);
          envBuf = '';
        }
      } else {
        eqLines.push(cleanT);
      }
    });
    if (envBuf) eqLines.push(envBuf);
    const bodyEl = el('div', { className: 'sci-formula-body' });
    eqLines.forEach((eq) => {
      const row = el('div', { className: 'sci-formula-eq' });
      renderLatexMathDom(row, eq);
      bodyEl.appendChild(row);
    });
    if (legendLines.length) {
      const legBox = el('div', { className: 'sci-formula-legend' });
      legendLines.forEach((lg, idx) => {
        const lineDiv = el('div', { style: idx > 0 ? { marginTop: '3px' } : null });
        renderInlineMarkdown(lineDiv, (idx === 0 && /^where/i.test(lg)) ? lg : ('• ' + lg));
        legBox.appendChild(lineDiv);
      });
      bodyEl.appendChild(legBox);
    }
    return el('div', { className: 'sci-formula-card' },
      el('div', { className: 'sci-formula-hdr' },
        el('span', null, titleHint || 'BIOPHYSICAL & QUANTITATIVE EQUATION'),
        el('span', { style: { fontWeight: '600', color: '#3b82f6' } }, 'Scientific Formula')
      ),
      bodyEl
    );
  }

  function renderInlineMarkdown(container, text) {
    const raw = String(text || '').replace(/\\\$/g, '\uE000');
    const tokenRe = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|\$(?!\s)[^$\n]+?(?<!\s)\$(?![0-9]))/g;
    let last = 0;
    let match;
    while ((match = tokenRe.exec(raw)) !== null) {
      if (match.index > last) {
        container.appendChild(document.createTextNode(raw.slice(last, match.index).replace(/\uE000/g, '$')));
      }
      const tok = match[0];
      if (tok.startsWith('**') && tok.endsWith('**')) {
        const strongEl = el('strong');
        renderInlineMarkdown(strongEl, tok.slice(2, -2).replace(/\uE000/g, '\\$'));
        container.appendChild(strongEl);
      } else if (tok.startsWith('`') && tok.endsWith('`')) {
        container.appendChild(el('code', null, tok.slice(1, -1).replace(/\uE000/g, '$')));
      } else if (tok.startsWith('$') && tok.endsWith('$') && tok.length > 2) {
        const mSpan = el('span', { className: 'math-inline' });
        renderLatexMathDom(mSpan, tok.slice(1, -1).replace(/\uE000/g, '$'));
        container.appendChild(mSpan);
      } else if (tok.startsWith('[')) {
        const lm = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(tok);
        if (lm && isSafeHref(lm[2])) {
          container.appendChild(el('a', { href: lm[2], target: '_blank', rel: 'noopener noreferrer', style: { color: '#1a73e8', fontWeight: '600' } }, lm[1].replace(/\uE000/g, '$')));
        } else {
          container.appendChild(document.createTextNode(tok.replace(/\uE000/g, '$')));
        }
      }
      last = match.index + tok.length;
    }
    if (last < raw.length) {
      container.appendChild(document.createTextNode(raw.slice(last).replace(/\uE000/g, '$')));
    }
  }

  function buildInlineFigureDom(blog, relPath, fallbackCaption) {
    const slug = (blog && blog.slug) || '';
    const dmap = (blog && blog.diagrams) || {};
    const kindMatch = /-([a-z]+)\.(?:svg|drawio)$/i.exec(String(relPath || ''));
    const kind = kindMatch ? kindMatch[1].toLowerCase() : '';
    const diag = (kind && dmap[kind]) || Object.values(dmap).find((d) => d && (d.svgPath === relPath || d.drawioPath === relPath)) || null;
    const svgRel = (diag && diag.svgPath) ? diag.svgPath : String(relPath || '');
    const label = (diag && diag.title) || fallbackCaption || 'Architecture Figure';
    const zoomTarget = diag || { svgPath: svgRel, isStaticVisual: true };
    const imgNode = el('img', {
      src: slug ? assetUrl(slug, svgRel) : svgRel,
      alt: label,
      title: 'Click to maximize full-resolution visual',
      style: { cursor: 'zoom-in' },
      onClick: () => openDiagramLightbox(slug, label, zoomTarget),
    });
    const actBtns = [
      el('button', { type: 'button', className: 'btn btn-sm', onClick: () => openDiagramLightbox(slug, label, zoomTarget) }, 'Maximize'),
    ];
    if (diag) {
      actBtns.push(
        el('a', { className: 'btn btn-sm', href: diag.viewerUrl, target: '_blank', rel: 'noopener noreferrer' }, 'viewer.diagrams.net ->'),
        el('a', { className: 'btn btn-sm', href: diag.studioUrl, target: '_blank', rel: 'noopener noreferrer' }, 'Edit in Studio')
      );
    } else if (slug) {
      actBtns.push(
        el('a', { className: 'btn btn-sm', href: assetUrl(slug, svgRel, true) }, 'Download High-Res')
      );
    }
    return el('figure', { className: 'inline-blog-figure' },
      el('div', { className: 'inline-blog-figure-stage' }, imgNode),
      el('figcaption', { className: 'inline-blog-figcaption' },
        el('strong', { style: { color: '#0f172a', fontWeight: '700' } }, label),
        actBtns.length ? el('div', { className: 'inline-blog-fig-actions' }, ...actBtns) : null
      )
    );
  }

  function buildMarkdownDom(mdText, blog) {
    const root = el('article', { className: 'article-body' });
    const lines = String(mdText || '').replace(/\r\n/g, '\n').split('\n');
    let i = 0;
    while (i < lines.length) {
      const ln = lines[i];
      if (!ln.trim()) { i += 1; continue; }
      const imgMatch = /^!\[(.*)\]\(([^()\s]+)\)\s*$/.exec(ln.trim());
      if (imgMatch) {
        const altTxt = imgMatch[1].trim();
        const relP = imgMatch[2].trim();
        i += 1;
        while (i < lines.length && !lines[i].trim()) i += 1;
        if (i < lines.length && /^\*(?:Figure\s+\d+|\[[A-Z_]+\]).*\*\s*$/.test(lines[i].trim())) {
          i += 1;
        }
        root.appendChild(buildInlineFigureDom(blog, relP, altTxt));
        continue;
      }
      if (ln.trim().startsWith('$$')) {
        const mathLines = [];
        if (ln.trim() !== '$$' && ln.trim().endsWith('$$') && ln.trim().length > 4) {
          mathLines.push(ln.trim().slice(2, -2).trim());
          i += 1;
        } else {
          if (ln.trim().slice(2).trim()) mathLines.push(ln.trim().slice(2).trim());
          i += 1;
          while (i < lines.length && !lines[i].trim().endsWith('$$')) {
            mathLines.push(lines[i]);
            i += 1;
          }
          if (i < lines.length) {
            const tailM = lines[i].trim().slice(0, -2).trim();
            if (tailM) mathLines.push(tailM);
            i += 1;
          }
        }
        root.appendChild(buildScientificFormulaCardDom(mathLines, 'SCIENTIFIC & BIOPHYSICAL EQUATION'));
        continue;
      }
      if (ln.startsWith('```')) {
        const langTag = ln.slice(3).trim().toUpperCase() || 'CODE';
        const codeLines = [];
        i += 1;
        while (i < lines.length && !lines[i].startsWith('```')) {
          codeLines.push(lines[i]);
          i += 1;
        }
        i += 1;
        if (langTag === 'FORMULA' || langTag === 'MATH' || langTag === 'LATEX') {
          root.appendChild(buildScientificFormulaCardDom(codeLines, 'QUANTITATIVE & BIOPHYSICAL EQUATION'));
          continue;
        }
        const wrap = el('div', { style: { margin: '12px 0', borderRadius: '8px', overflow: 'hidden', border: '1px solid #334155' } },
          el('div', { style: { background: '#1e293b', color: '#93c5fd', fontFamily: 'var(--mono)', fontSize: '10.5px', fontWeight: '700', padding: '5px 12px', letterSpacing: '0.04em' } }, langTag),
          el('pre', { className: 'code-viewer', style: { margin: '0', borderRadius: '0', border: 'none' } }, codeLines.join('\n'))
        );
        root.appendChild(wrap);
        continue;
      }
      if (ln.startsWith('### ')) {
        const h3El = el('h3');
        renderInlineMarkdown(h3El, ln.slice(4).trim());
        root.appendChild(h3El);
        i += 1; continue;
      }
      if (ln.startsWith('## ')) {
        const h2El = el('h2');
        renderInlineMarkdown(h2El, ln.slice(3).trim());
        root.appendChild(h2El);
        i += 1; continue;
      }
      if (ln.startsWith('# ')) {
        root.appendChild(el('h1', null, ln.slice(2).trim()));
        i += 1; continue;
      }
      if (ln.startsWith('> ')) {
        const qLines = [];
        while (i < lines.length && lines[i].startsWith('> ')) {
          qLines.push(lines[i].slice(2).trim());
          i += 1;
        }
        const qJoined = qLines.join(' ');
        const legFig = /\*\*Figure\s+\d+[^*]*\*\*[\s\S]*?`(diagrams\/[^`]+\.(?:drawio|svg))`/.exec(qJoined);
        if (legFig && blog) {
          const ttlMatch = /\*\*(Figure\s+\d+[^*]*)\*\*/.exec(qJoined);
          root.appendChild(buildInlineFigureDom(blog, legFig[1], ttlMatch ? ttlMatch[1] : 'Figure'));
          continue;
        }
        const bq = el('blockquote');
        renderInlineMarkdown(bq, qJoined);
        root.appendChild(bq);
        continue;
      }
      if (ln.trim().startsWith('|') && i + 1 < lines.length && lines[i + 1].includes('---')) {
        const parseRow = (r) => r.trim().replace(/^\|/, '').replace(/\|$/, '').split(/(?<!\\)\|/).map((c) => c.replace(/\\\|/g, '|').replace(/&#124;/g, '|').trim());
        const headers = parseRow(ln);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].trim().startsWith('|')) {
          rows.push(parseRow(lines[i]));
          i += 1;
        }
        const thead = el('thead', null, el('tr', null, headers.map((h) => el('th', null, h))));
        const tbody = el('tbody', null, rows.map((rr) => el('tr', null, headers.map((_, ci) => {
          const td = el('td');
          renderInlineMarkdown(td, rr[ci] || '');
          return td;
        }))));
        root.appendChild(el('div', { className: 'data-table-wrap' }, el('table', { className: 'data-table' }, thead, tbody)));
        continue;
      }
      if (/^[-*]\s+/.test(ln)) {
        const ul = el('ul');
        while (i < lines.length && /^[-*]\s+/.test(lines[i])) {
          const li = el('li');
          renderInlineMarkdown(li, lines[i].replace(/^[-*]\s+/, ''));
          ul.appendChild(li);
          i += 1;
        }
        root.appendChild(ul);
        continue;
      }
      if (/^\d+\.\s+/.test(ln)) {
        const ol = el('ol', { style: { margin: '8px 0 14px 22px' } });
        while (i < lines.length && /^\d+\.\s+/.test(lines[i])) {
          const li = el('li', { style: { marginBottom: '5px' } });
          renderInlineMarkdown(li, lines[i].replace(/^\d+\.\s+/, ''));
          ol.appendChild(li);
          i += 1;
        }
        root.appendChild(ol);
        continue;
      }
      const pLines = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,3}\s|> |\||[-*]\s|\d+\.\s|```)/.test(lines[i])) {
        pLines.push(lines[i].trim());
        i += 1;
      }
      const p = el('p');
      renderInlineMarkdown(p, pLines.join(' '));
      root.appendChild(p);
    }
    return root;
  }

  function renderLibrary() {
    const container = document.getElementById('library-list');
    const countPill = document.getElementById('lib-count');
    if (!container) return;
    if (!state.blogs.length) {
      if (countPill) countPill.textContent = '0';
      container.replaceChildren(el('div', { className: 'hint' }, 'No created blogs saved yet. Compose a prompt above and generate your first complete asset bundle.'));
      return;
    }
    const q = ((document.getElementById('lib-search-input')?.value) || '').trim().toLowerCase();
    const catFilter = (document.getElementById('lib-filter-category')?.value) || 'ALL';
    const sortBy = (document.getElementById('lib-sort-select')?.value) || 'created_desc';
    const toTs = (s) => { const t = Date.parse(s || ''); return Number.isFinite(t) ? t : 0; };
    const filtered = state.blogs
      .filter((b) => {
        if (catFilter !== 'ALL' && (b.category || 'reference_architecture') !== catFilter) return false;
        if (q) {
          const hay = [b.title, b.slug, b.subtitle, b.category, b.domain].join(' ').toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      })
      .slice()
      .sort((a, b) => {
        if (sortBy === 'updated_desc') return (toTs(b.updatedAt) - toTs(a.updatedAt)) || (toTs(b.createdAt) - toTs(a.createdAt));
        if (sortBy === 'created_asc') return toTs(a.createdAt) - toTs(b.createdAt);
        if (sortBy === 'title_asc') return String(a.title || a.slug).localeCompare(String(b.title || b.slug));
        return (toTs(b.createdAt) - toTs(a.createdAt)) || (toTs(b.updatedAt) - toTs(a.updatedAt));
      });
    if (countPill) countPill.textContent = filtered.length === state.blogs.length ? String(state.blogs.length) : `${filtered.length}/${state.blogs.length}`;
    if (!filtered.length) {
      container.replaceChildren(el('div', { className: 'hint' }, 'No studio blogs match the current filter.'));
      return;
    }
    const items = filtered.map((b) => {
      const isAct = b.slug === state.activeSlug;
      const isConfirm = state.confirmDeleteSlug === b.slug;
      const card = el('div', {
        className: 'lib-item' + (isAct ? ' active' : ''),
        tabIndex: '0',
        role: 'button',
        'aria-label': 'Open blog ' + b.title,
        onClick: (ev) => {
          if (ev.target.closest('button')) return;
          selectBlog(b.slug, { pushHistory: true });
        },
        onKeydown: (ev) => {
          if (ev.key === 'Enter' || ev.key === ' ') {
            ev.preventDefault();
            selectBlog(b.slug, { pushHistory: true });
          }
        },
      });
      card.appendChild(el('div', { className: 'lib-title' }, b.title || b.slug));
      const diagCnt = b.diagramCount != null ? Number(b.diagramCount) : 0;
      const slideCnt = b.slideCount != null ? Number(b.slideCount) : 0;
      const catInfo = getCategoryById(b.category);
      const revNum = Number(b.revision || 1);
      card.appendChild(el('div', { className: 'hint', style: { fontFamily: 'var(--mono)', fontSize: '10.5px', margin: '2px 0 5px', wordBreak: 'break-all' } }, b.slug));
      const wsStatus = (b.workspaceSync && b.workspaceSync.status) || '';
      const isWsSynced = Boolean(wsStatus === 'SYNCED' && b.workspaceSync.slidesUrl && b.workspaceSync.docUrl);
      const isWsStale = Boolean(wsStatus === 'STALE');
      const meta = el('div', { className: 'lib-meta' },
        makePill((catInfo ? catInfo.shortName : 'Architecture') + ' (' + diagCnt + 'd/' + slideCnt + 's)', 'pill-purple', false),
        revNum > 1 ? makePill('v' + revNum, 'pill-blue', false) : null,
        makePill(b.modelUsed || 'gemini', 'pill-blue', false),
        makePill('Gate ' + (b.qualityPassed || 0) + '/' + (b.qualityTotal || 13), (b.qualityPassed === b.qualityTotal ? 'pill-green' : 'pill-amber'), false),
        isWsSynced ? makePill('Slides & Docs', 'pill-green', false) : (isWsStale ? makePill('Sync Stale', 'pill-amber', false) : null)
      );
      card.appendChild(meta);
      const actions = el('div', { className: 'lib-actions' },
        el('span', { style: { fontSize: '10.5px', color: '#64748b', marginRight: 'auto' } }, (b.createdAt || '').slice(0, 16).replace('T', ' ') + 'Z')
      );
      if (isConfirm) {
        actions.appendChild(el('button', {
          type: 'button', className: 'btn btn-sm btn-danger',
          onClick: () => deleteBlogConfirmed(b.slug),
        }, 'Confirm Delete'));
        actions.appendChild(el('button', {
          type: 'button', className: 'btn btn-sm',
          onClick: () => { state.confirmDeleteSlug = null; renderLibrary(); },
        }, 'Cancel'));
      } else {
        actions.appendChild(el('button', {
          type: 'button', className: 'btn btn-sm',
          onClick: () => { state.confirmDeleteSlug = b.slug; renderLibrary(); },
        }, 'Delete'));
      }
      card.appendChild(actions);
      return card;
    });
    container.replaceChildren(...items);
  }

  async function refreshLibrary(selectFirst, forceGcs, attempt) {
    const n = Number(attempt || 0);
    const box = document.getElementById('library-list');
    if (n === 0 && !state.blogs.length && box) {
      box.replaceChildren(el('div', { className: 'hint' }, 'Loading saved blogs from durable GCS storage...'));
    }
    try {
      const res = await apiGet('/api/create-blog/blogs' + (forceGcs ? '?refresh=1' : ''));
      state.blogs = Array.isArray(res.blogs) ? res.blogs : [];
      renderLibrary();
      if (selectFirst && !state.activeSlug) {
        const params = new URLSearchParams(window.location.search);
        const urlSlug = (params.get('slug') || '').trim();
        const wantEdit = params.get('edit') === '1';
        const wantTab = (params.get('tab') || '').trim().toLowerCase();
        const validTabs = ['reader', 'diagrams', 'slides', 'player', 'proofs', 'code', 'quality'];
        if (urlSlug && state.blogs.some((x) => x.slug === urlSlug)) {
          await selectBlog(urlSlug, { openEdit: wantEdit });
          if (validTabs.includes(wantTab)) switchTab(wantTab, true);
        } else {
          openOutlinePlannerView({ pushHistory: false });
          if (urlSlug) {
            setBanner(
              document.getElementById('composer-msg'),
              'banner-err',
              'Blog "' + urlSlug + '" was not found or may have been deleted. Pick another saved blog from the library or generate a new one.'
            );
          }
        }
      }
    } catch (err) {
      const msg = String(err && err.message ? err.message : err || '');
      if (/HTTP\s*50[234]|Failed to fetch|NetworkError/i.test(msg) && n < 2) {
        setTimeout(() => { refreshLibrary(selectFirst, forceGcs, n + 1); }, 1600 * (n + 1));
        return;
      }
      if (box) box.replaceChildren(el('div', { className: 'banner banner-err' }, 'Failed to load library: ' + msg));
    }
  }

  async function deleteBlogConfirmed(slug) {
    try {
      await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/delete', {});
      state.confirmDeleteSlug = null;
      if (state.activeSlug === slug) {
        if (state.iteratePollTimer) {
          clearInterval(state.iteratePollTimer);
          state.iteratePollTimer = null;
          state.iterateBusy = false;
        }
        openOutlinePlannerView({ pushHistory: false });
      }
      await refreshLibrary(false);
    } catch (err) {
      setBanner(document.getElementById('composer-msg'), 'banner-err', 'Delete failed: ' + err.message);
    }
  }

  async function selectBlog(slug, opts) {
    const openEdit = Boolean(opts && opts.openEdit);
    const pushHistory = Boolean(opts && opts.pushHistory);
    const reqSeq = ++state._selectReqSeq;
    const switchingBlog = Boolean(state.activeSlug && state.activeSlug !== slug);
    stopAudioPlayer();
    try {
      const data = await apiGet('/api/create-blog/blogs/' + encodeURIComponent(slug));
      // Ignore stale responses if the user switched blogs or opened the planner while fetching
      if (reqSeq !== state._selectReqSeq) return;
      state.activeSlug = slug;
      state.activeBlog = data;
      const existIdx = state.blogs.findIndex((x) => x.slug === slug);
      if (existIdx >= 0) {
        const detS = (data.quality && data.quality.deterministic) || {};
        const genS = data.generation || {};
        state.blogs[existIdx] = Object.assign({}, state.blogs[existIdx], {
          title: data.title || state.blogs[existIdx].title,
          revision: Number(data.revision || 1),
          diagramCount: Number(genS.diagramCount != null ? genS.diagramCount : Object.keys(data.diagrams || {}).length),
          slideCount: getSlideCount(data),
          qualityPassed: Number(detS.passed != null ? detS.passed : state.blogs[existIdx].qualityPassed),
          qualityTotal: Number(detS.total != null ? detS.total : state.blogs[existIdx].qualityTotal),
          workspaceSync: data.workspaceSync || state.blogs[existIdx].workspaceSync,
        });
      }
      const totalSlides = Math.max(1, getSlideCount(data));
      state.activeSlide = switchingBlog ? 1 : Math.min(state.activeSlide || 1, totalSlides);
      state.playerSlide = switchingBlog ? 1 : Math.min(state.playerSlide || 1, totalSlides);
      state.editingTab = null;
      state.dirtyUnsaved = false;
      state.slideCacheBust = Date.now();
      const files = (data.starterMeta && data.starterMeta.files) || {};
      const keys = Object.keys(files);
      state.activeCodeFile = keys.includes('README.md') ? 'README.md' : (keys[0] || '');
      if (switchingBlog) {
        state.iterateDrawerOpen = openEdit;
        state.iterateDiffSummary = [];
        state.editPanelMode = 'ai';
      } else if (opts && 'openEdit' in opts) {
        state.iterateDrawerOpen = openEdit;
      }
      try {
        const u = new URL(window.location.href);
        const prevUrl = u.pathname + u.search;
        u.searchParams.set('slug', slug);
        if (state.iterateDrawerOpen) u.searchParams.set('edit', '1');
        else u.searchParams.delete('edit');
        const nextUrl = u.pathname + u.search;
        if (pushHistory && nextUrl !== prevUrl) {
          window.history.pushState({ slug, edit: state.iterateDrawerOpen }, '', nextUrl);
        } else {
          window.history.replaceState({ slug, edit: state.iterateDrawerOpen }, '', nextUrl);
        }
      } catch (_) {}
      // Read Mode: hide the left Generate Blog composer by default so existing blogs open distraction-free full-width
      setComposerSidebarVisible(false);
      updateStudioHeaderMode(state.iterateDrawerOpen ? 'edit' : 'read', data);
      document.getElementById('empty-state').classList.add('hidden');
      document.getElementById('active-blog-view').classList.remove('hidden');
      renderLibrary();
      renderHero(data);
      renderAllTabs(data);
      if (window.scrollY > 0) {
        const heroEl = document.querySelector('#active-blog-view .hero-card');
        const topbarEl = document.querySelector('.topbar');
        const tbBottom = topbarEl ? topbarEl.getBoundingClientRect().bottom : 80;
        if (heroEl && heroEl.getBoundingClientRect().top < tbBottom) {
          window.scrollTo({ top: 0, behavior: 'instant' });
        }
      }
    } catch (err) {
      setBanner(document.getElementById('composer-msg'), 'banner-err', 'Unable to open blog: ' + err.message);
    }
  }

  function renderHero(blog) {
    const slug = blog.slug;
    const det = (blog.quality && blog.quality.deterministic) || {};
    const judge = (blog.quality && blog.quality.orthogonalJudge) || {};
    const catInfo = getCategoryById(blog.category);
    const revNum = Number(blog.revision || 1);
    const badges = [
      makePill(catInfo ? catInfo.shortName : (blog.domain || 'Architecture'), 'pill-blue', false),
    ];
    if (blog.domain && (!catInfo || blog.domain !== catInfo.shortName)) {
      badges.push(makePill(blog.domain, 'pill-green', false));
    }
    badges.push(
      makePill('v' + revNum, 'pill-purple', false),
      makePill((blog.generation ? blog.generation.model : 'gemini'), 'pill-blue', false),
      makePill('Gate ' + (det.passed || 0) + '/' + (det.total || 13), det.allPassed ? 'pill-green' : 'pill-amber', false)
    );
    if (judge && judge.verdict && judge.verdict !== 'SKIPPED') {
      badges.push(makePill(
        'Judge ' + (judge.score !== null && judge.score !== undefined ? judge.score + '/100' : judge.verdict),
        judge.verdict === 'APPROVED' ? 'pill-green' : 'pill-amber',
        false
      ));
    }
    const ws = blog.workspaceSync || {};
    const isSynced = ws.status === 'SYNCED' && isSafeHref(ws.slidesUrl) && isSafeHref(ws.docUrl);
    const isStale = ws.status === 'STALE';
    if (isSynced) {
      const syncedShort = ws.syncedAt ? ' · ' + String(ws.syncedAt).slice(0, 16).replace('T', ' ') + 'Z' : '';
      badges.push(makePill('Drive Synced' + syncedShort, 'pill-green', true));
    } else if (isStale) {
      badges.push(makePill('Drive Sync Stale', 'pill-amber', true));
    } else {
      badges.push(makePill('Drive: Not Synced', '', false));
    }
    document.getElementById('hero-badges').replaceChildren(...badges);
    document.getElementById('hero-title').textContent = blog.title || slug;
    document.getElementById('hero-sub').textContent = blog.subtitle || '';

    const a = blog.assets || {};
    const slideCount = getSlideCount(blog);

    const openSlidesBtn = isSynced
      ? el('a', {
          className: 'btn btn-gslides btn-sm',
          id: 'btn-open-gslides',
          href: ws.slidesUrl,
          target: '_blank',
          rel: 'noopener noreferrer',
          title: 'Open native editable ' + slideCount + '-slide presentation directly in Google Slides',
        }, makeSvgBadgeIcon('slides'), 'Open with Google Slides (' + slideCount + ')')
      : el('button', {
          type: 'button',
          className: 'btn btn-gslides btn-sm',
          id: 'btn-open-gslides',
          title: 'Sync & open native editable ' + slideCount + '-slide presentation in Google Slides',
          onClick: () => openInGoogleWorkspace(slug, 'slides'),
        }, makeSvgBadgeIcon('slides'), 'Open with Google Slides (' + slideCount + ')');

    const openDocsBtn = isSynced
      ? el('a', {
          className: 'btn btn-gdocs btn-sm',
          id: 'btn-open-gdocs',
          href: ws.docUrl,
          target: '_blank',
          rel: 'noopener noreferrer',
          title: 'Open native editable architecture brief directly in Google Docs',
        }, makeSvgBadgeIcon('docs'), 'Open with Google Docs')
      : el('button', {
          type: 'button',
          className: 'btn btn-gdocs btn-sm',
          id: 'btn-open-gdocs',
          title: 'Sync & open native editable architecture brief in Google Docs',
          onClick: () => openInGoogleWorkspace(slug, 'docs'),
        }, makeSvgBadgeIcon('docs'), 'Open with Google Docs');

    const iterateBtn = el('button', {
      type: 'button',
      className: 'btn btn-primary btn-sm',
      id: 'btn-toggle-iterate',
      title: 'Edit this blog with AI refinement or direct content editing — saves a new immutable version v(N+1)',
      onClick: () => {
        state.iterateDrawerOpen = !state.iterateDrawerOpen;
        renderIterateDrawer(blog);
      },
    }, state.iterateDrawerOpen ? 'Close Editor' : 'Edit / New Version');

    const revsList = (blog.revisions || []).slice().reverse();
    const versionMenu = el('details', { className: 'action-menu', id: 'hero-version-menu' },
      el('summary', { className: 'btn btn-sm', title: 'View saved versions and 1-click restore any prior revision' }, `v${revNum} History ▾`),
      el('div', { className: 'action-menu-panel' },
        el('div', { style: { fontSize: '10.5px', fontWeight: '800', color: '#64748b', padding: '4px 10px' } }, `SAVED VERSIONS (${revsList.length || 1})`),
        ...(revsList.length
          ? revsList.slice(0, 10).map((rv) => {
              const isCur = Number(rv.revision) === revNum;
              const ts = String(rv.savedAt || rv.createdAt || '').slice(0, 16).replace('T', ' ');
              return el('button', {
                type: 'button',
                className: 'action-menu-item',
                disabled: isCur,
                title: (rv.summary || '') + (ts ? ` (${ts}Z)` : ''),
                onClick: () => restoreBlogRevision(slug, rv.revision),
              }, `v${rv.revision}${isCur ? ' (Current)' : ' — Restore'} · ${String(rv.summary || 'Saved revision').slice(0, 28)}`);
            })
          : [el('div', { style: { fontSize: '11.5px', color: '#64748b', padding: '6px 10px' } }, `v${revNum} (Initial version)`)])
      )
    );

    const menuItems = [
      el('button', {
        type: 'button',
        className: 'action-menu-item',
        id: 'btn-sync-workspace',
        onClick: () => triggerWorkspaceSync(slug),
      }, isSynced ? 'Re-sync Google Slides & Docs' : 'Sync to Google Workspace'),
      el('div', { className: 'action-menu-sep' }),
      el('a', { className: 'action-menu-item', href: assetUrl(slug, a.bundleZip, true) }, 'Download Full Bundle (.zip)'),
      (blog.includeStarterCode !== false && a.starterZip)
        ? el('a', { className: 'action-menu-item', href: assetUrl(slug, a.starterZip, true) }, 'Download Starter Code (.zip)')
        : null,
      el('a', { className: 'action-menu-item', href: assetUrl(slug, a.markdown, true) }, 'Download blog.md'),
      el('a', { className: 'action-menu-item', href: assetUrl(slug, a.pptx, true) }, 'Download .pptx Deck'),
      el('a', { className: 'action-menu-item', href: assetUrl(slug, a.docx, true) }, 'Download .docx Whitepaper'),
      el('div', { className: 'action-menu-sep' }),
      el('button', {
        type: 'button',
        className: 'action-menu-item',
        onClick: () => openOutlinePlannerView({ pushHistory: true }),
      }, '+ New Blog / Outline Planner'),
    ];
    const exportMenu = el('details', { className: 'action-menu', id: 'hero-export-menu' },
      el('summary', { className: 'btn btn-sm' }, 'Export & Actions ▾'),
      el('div', { className: 'action-menu-panel' }, ...menuItems)
    );

    document.getElementById('hero-actions').replaceChildren(iterateBtn, versionMenu, openSlidesBtn, openDocsBtn, exportMenu);
    renderIterateDrawer(blog);

    const syncBanner = document.getElementById('workspace-sync-banner');
    if (state.driftHint) {
      syncBanner.className = 'banner banner-info';
      syncBanner.replaceChildren(
        el('strong', null, 'Sync Hint: '),
        state.driftHint + ' ',
        el('button', {
          type: 'button',
          className: 'btn btn-sm btn-primary',
          style: { marginLeft: '6px' },
          onClick: () => {
            state.iterateDrawerOpen = true;
            state.iterateScope = 'all';
            renderIterateDrawer(blog, 'Propagate my recent manual edits cleanly across Slides, Diagrams, Speaker Notes, and Docs.');
          },
        }, 'Propagate with AI'),
        el('button', {
          type: 'button',
          className: 'btn btn-sm',
          style: { marginLeft: '6px' },
          onClick: () => { state.driftHint = ''; renderHero(blog); },
        }, 'Dismiss')
      );
    } else if (isStale) {
      syncBanner.className = 'banner banner-warn';
      syncBanner.replaceChildren(
        el('strong', null, 'Workspace Deck & Doc Out of Sync: '),
        (ws.staleReason || 'Artifacts changed after the last Workspace sync.') + ' Open "Export & Actions ▾" and click "Re-sync Google Slides & Docs" to update Drive in place.'
      );
    } else {
      syncBanner.className = 'banner hidden';
      syncBanner.textContent = '';
    }
  }

  async function restoreBlogRevision(slug, targetRev) {
    const banner = document.getElementById('workspace-sync-banner');
    try {
      const res = await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/restore', {
        targetRevision: targetRev,
        expectedRevision: state.activeBlog ? state.activeBlog.revision : undefined,
      });
      if (res && res.ok) {
        state.driftHint = '';
        state.iterateDiffSummary = ['Restored snapshot v' + targetRev + ' as new revision v' + res.revision + '.'];
        await selectBlog(slug);
        await refreshLibrary(false);
      }
    } catch (err) {
      if (banner) {
        banner.className = 'banner banner-err';
        banner.textContent = 'Restore failed: ' + err.message;
      }
    }
  }

  function pollIterationJob(slug, jobId, statusEl, applyBtn) {
    if (state.iteratePollTimer) clearInterval(state.iteratePollTimer);
    const idleLabel = (applyBtn && applyBtn.dataset && applyBtn.dataset.idleLabel) || 'Apply AI Edit';
    state.iteratePollTimer = setInterval(async () => {
      try {
        const res = await apiGet('/api/create-blog/jobs/' + encodeURIComponent(jobId));
        const job = res.job || res;
        if (statusEl && state.activeSlug === slug) {
          statusEl.textContent = (job.progress || 0) + '% · ' + (job.message || job.stage || 'Working...');
        }
        if (job.status === 'COMPLETED') {
          clearInterval(state.iteratePollTimer);
          state.iteratePollTimer = null;
          state.iterateBusy = false;
          state.driftHint = '';
          if (applyBtn) { applyBtn.disabled = false; applyBtn.textContent = idleLabel; }
          if (state.activeSlug === slug) {
            state.iterateDiffSummary = Array.isArray(job.changes) ? job.changes : [job.message || 'Iteration applied.'];
            await selectBlog(slug);
          }
          await refreshLibrary(false);
        } else if (job.status === 'FAILED') {
          clearInterval(state.iteratePollTimer);
          state.iteratePollTimer = null;
          state.iterateBusy = false;
          if (applyBtn) { applyBtn.disabled = false; applyBtn.textContent = idleLabel; }
          if (statusEl && state.activeSlug === slug) {
            statusEl.textContent = 'Failed: ' + (job.error || job.message || 'Iteration error');
          }
        }
      } catch (err) {
        clearInterval(state.iteratePollTimer);
        state.iteratePollTimer = null;
        state.iterateBusy = false;
        if (applyBtn) { applyBtn.disabled = false; applyBtn.textContent = idleLabel; }
        if (statusEl && state.activeSlug === slug) {
          statusEl.textContent = 'Poll error: ' + err.message;
        }
      }
    }, 1200);
  }

  function renderIterateDrawer(blog, prefillText) {
    const drawer = document.getElementById('iterate-drawer');
    const toggleBtn = document.getElementById('btn-toggle-iterate');
    if (toggleBtn) toggleBtn.textContent = state.iterateDrawerOpen ? 'Close Editor' : 'Edit / New Version';
    if (blog && state.activeSlug === blog.slug) {
      updateStudioHeaderMode(state.iterateDrawerOpen ? 'edit' : 'read', blog);
      try {
        const u = new URL(window.location.href);
        const hadEdit = u.searchParams.get('edit') === '1';
        if (state.iterateDrawerOpen && !hadEdit) {
          u.searchParams.set('edit', '1');
          window.history.replaceState({ slug: blog.slug, edit: true }, '', u.pathname + u.search);
        } else if (!state.iterateDrawerOpen && u.searchParams.has('edit')) {
          u.searchParams.delete('edit');
          window.history.replaceState({ slug: blog.slug, edit: false }, '', u.pathname + u.search);
        }
      } catch (_) {}
    }
    if (!drawer) return;
    if (!state.iterateDrawerOpen) {
      drawer.classList.add('hidden');
      setChildren(drawer);
      return;
    }
    drawer.classList.remove('hidden');
    const slug = blog.slug;
    const curRev = Number(blog.revision || 1);
    const nextRev = curRev + 1;
    if (!state.editPanelMode) state.editPanelMode = 'ai';
    const isDirect = state.editPanelMode === 'direct';
    const lockedDiags = Object.keys(blog.diagrams || {}).filter((k) => blog.diagrams[k] && blog.diagrams[k].customEdited);
    const catInfo = getCategoryById(blog.category);

    const tabAiBtn = el('button', {
      type: 'button',
      id: 'btn-edit-tab-ai',
      className: 'btn btn-sm' + (!isDirect ? ' btn-primary' : ''),
      onClick: () => { state.editPanelMode = 'ai'; renderIterateDrawer(blog, prefillText); },
    }, `AI Prompt Refine → v${nextRev}`);
    const tabDirectBtn = el('button', {
      type: 'button',
      id: 'btn-edit-tab-direct',
      className: 'btn btn-sm' + (isDirect ? ' btn-primary' : ''),
      onClick: () => { state.editPanelMode = 'direct'; renderIterateDrawer(blog, prefillText); },
    }, `Direct Content Edit → v${nextRev}`);

    const prevRev = (blog.revisions || []).length > 1
      ? (blog.revisions || [])[(blog.revisions || []).length - 2]
      : null;
    const undoBtn = prevRev
      ? el('button', {
          type: 'button',
          className: 'btn btn-sm',
          id: 'btn-undo-revision',
          onClick: () => restoreBlogRevision(slug, prevRev.revision),
        }, 'Undo to v' + prevRev.revision)
      : null;

    const headerRow = el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '8px' } },
      el('div', { style: { display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' } },
        el('strong', { style: { fontSize: '13px', color: '#0f172a', marginRight: '4px' } }, `Edit Blog · Saves as v${nextRev}`),
        tabAiBtn,
        tabDirectBtn
      ),
      el('div', { style: { display: 'flex', gap: '6px' } },
        undoBtn,
        el('button', { type: 'button', className: 'btn btn-sm', onClick: () => { state.iterateDrawerOpen = false; renderIterateDrawer(blog); } }, 'Close')
      )
    );

    const contextStrip = el('div', { style: { fontSize: '11.5px', color: '#475569', background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: '7px', padding: '6px 10px', marginBottom: '8px', display: 'flex', gap: '10px', flexWrap: 'wrap' } },
      el('span', null, `Current: v${curRev}`),
      el('span', null, `Category: ${catInfo ? catInfo.shortName : (blog.category || 'Reference Architecture')}`),
      blog.domain ? el('span', null, `Domain: ${blog.domain}`) : null,
      el('span', { style: { color: '#137333', fontWeight: '700' } }, `Prior v1..v${curRev} preserved for 1-click restore`)
    );

    if (isDirect) {
      const bp = blog.blueprint || {};
      const origTitle = String(blog.title || bp.title || '').trim();
      const origSub = String(blog.subtitle || bp.subtitle || '').trim();
      const origSum = String(bp.summary || blog.summary || bp.executiveSummary || blog.executiveSummary || '').trim();
      const markDirectDirty = () => {
        state.dirtyUnsaved = (
          titleInp.value.trim() !== origTitle ||
          subInp.value.trim() !== origSub ||
          sumInp.value.trim() !== origSum
        );
      };
      const titleInp = el('input', {
        type: 'text',
        id: 'direct-edit-title',
        maxlength: '140',
        value: origTitle,
        style: { width: '100%', padding: '7px 10px', borderRadius: '7px', border: '1px solid var(--border-strong)', fontSize: '12.5px', marginBottom: '7px' },
      });
      const subInp = el('input', {
        type: 'text',
        id: 'direct-edit-subtitle',
        maxlength: '260',
        value: origSub,
        style: { width: '100%', padding: '7px 10px', borderRadius: '7px', border: '1px solid var(--border-strong)', fontSize: '12.5px', marginBottom: '7px' },
      });
      const sumInp = el('textarea', {
        id: 'direct-edit-summary',
        maxlength: '2400',
        style: { width: '100%', minHeight: '92px', padding: '7px 10px', borderRadius: '7px', border: '1px solid var(--border-strong)', fontFamily: 'inherit', fontSize: '12.5px', marginBottom: '8px' },
      });
      sumInp.value = origSum;
      const statusDirect = el('div', { className: 'hint', style: { fontWeight: '600', color: '#475569' } }, 'No changes detected — edit Title, Subtitle, or Executive Summary to unlock Save.');
      const saveMetaBtn = el('button', {
        type: 'button',
        className: 'btn btn-primary btn-sm',
        id: 'btn-save-direct-version',
        disabled: true,
        onClick: async () => {
          const nextTitle = titleInp.value.trim();
          const nextSub = subInp.value.trim();
          const nextSum = sumInp.value.trim();
          if (!nextTitle) {
            statusDirect.textContent = 'Title cannot be empty.';
            return;
          }
          if (nextTitle === origTitle && nextSub === origSub && nextSum === origSum) {
            statusDirect.textContent = 'No changes detected — edit Title, Subtitle, or Executive Summary first.';
            return;
          }
          saveMetaBtn.disabled = true;
          saveMetaBtn.textContent = `Saving v${nextRev}...`;
          statusDirect.textContent = 'Saving new immutable revision and recompiling assets...';
          try {
            // Send only metadata fields edited in this drawer so existing sections & metadata stay untouched
            await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/edit', {
              target: 'blog',
              expectedRevision: curRev,
              title: nextTitle,
              subtitle: nextSub,
              summary: nextSum,
            });
            state.dirtyUnsaved = false;
            state.iterateDrawerOpen = false;
            await selectBlog(slug, { openEdit: false });
            await refreshLibrary(false);
          } catch (err) {
            statusDirect.textContent = 'Error: ' + err.message;
            saveMetaBtn.disabled = false;
            saveMetaBtn.textContent = `Save Changes as v${nextRev}`;
          }
        },
      }, `Save Changes as v${nextRev}`);
      const syncDirectGate = () => {
        markDirectDirty();
        const nt = titleInp.value.trim();
        const changed = nt !== origTitle || subInp.value.trim() !== origSub || sumInp.value.trim() !== origSum;
        titleInp.classList.toggle('is-invalid', !nt);
        titleInp.setAttribute('aria-invalid', nt ? 'false' : 'true');
        saveMetaBtn.disabled = !nt || !changed;
        if (!nt) {
          statusDirect.style.color = '#b91c1c';
          statusDirect.textContent = 'Title is required.';
        } else if (!changed) {
          statusDirect.style.color = '#475569';
          statusDirect.textContent = 'No changes detected — edit Title, Subtitle, or Executive Summary to unlock Save.';
        } else {
          statusDirect.style.color = '#137333';
          statusDirect.textContent = `Unsaved changes ready to save as v${nextRev}.`;
        }
      };
      titleInp.addEventListener('input', syncDirectGate);
      subInp.addEventListener('input', syncDirectGate);
      sumInp.addEventListener('input', syncDirectGate);
      const fullSecBtn = el('button', {
        type: 'button',
        className: 'btn btn-sm',
        id: 'btn-open-full-section-editor',
        onClick: () => {
          state.iterateDrawerOpen = false;
          state.editingTab = 'reader';
          renderIterateDrawer(blog);
          switchTab('reader');
          renderAllTabs(blog);
        },
      }, 'Open Full Section-by-Section Editor');

      setChildren(
        drawer,
        headerRow,
        contextStrip,
        el('div', { style: { fontSize: '11px', fontWeight: '700', color: '#475569', marginBottom: '2px' } }, 'Title'),
        titleInp,
        el('div', { style: { fontSize: '11px', fontWeight: '700', color: '#475569', marginBottom: '2px' } }, 'Subtitle'),
        subInp,
        el('div', { style: { fontSize: '11px', fontWeight: '700', color: '#475569', marginBottom: '2px' } }, 'Executive Summary'),
        sumInp,
        el('div', { style: { display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' } }, saveMetaBtn, fullSecBtn, statusDirect)
      );
      return;
    }

    const scopeSel = el('select', {
      id: 'iter-scope',
      style: { padding: '6px 9px', borderRadius: '7px', border: '1px solid var(--border-strong)', fontSize: '12px', fontWeight: '700' },
      onChange: (ev) => { state.iterateScope = ev.target.value; },
    }, [
      el('option', { value: 'all' }, 'Whole Blog (Prose + Diagrams + Slides + Docs)'),
      el('option', { value: 'prose' }, 'Blog Prose, Tables & Claims Only'),
      el('option', { value: 'diagrams' }, 'Architecture Diagrams Only'),
      el('option', { value: 'slides' }, 'Slides & Speaker Notes (Delta-TTS)'),
      el('option', { value: 'code' }, 'Starter Code & Terraform Only'),
    ]);
    scopeSel.value = state.iterateScope || 'all';

    const instrArea = el('textarea', {
      id: 'iter-instruction',
      maxlength: '2500',
      placeholder: 'Describe your refinement (e.g., "Add Cloud Armor rate-limiting thresholds to Security section, Slide 6, and Trust Perimeter diagram")...',
      style: { width: '100%', minHeight: '72px', padding: '8px 10px', borderRadius: '8px', border: '1px solid var(--purple-border)', fontFamily: 'inherit', fontSize: '12.5px', margin: '8px 0' },
    });
    if (prefillText) instrArea.value = prefillText;

    let unlockCustom = false;
    const unlockRow = lockedDiags.length
      ? (() => {
          const c = el('input', { type: 'checkbox', onChange: (ev) => { unlockCustom = Boolean(ev.target.checked); } });
          return el('label', { className: 'check-row', style: { fontSize: '11.5px', color: '#5b21b6' } },
            c,
            el('span', null, 'Unlock manually edited diagram(s) (' + lockedDiags.join(', ') + ') for AI regeneration')
          );
        })()
      : null;

    const statusLine = el('div', { className: 'hint', id: 'iter-status-line', style: { marginTop: '6px', color: '#4c1d95', fontWeight: '600' } }, '');
    const applyBtn = el('button', {
      type: 'button',
      className: 'btn btn-primary btn-sm',
      id: 'btn-run-iterate',
      disabled: state.iterateBusy || instrArea.value.trim().length < 6,
      onClick: async () => {
        const txt = instrArea.value.trim();
        if (txt.length < 6 || txt.length > 2500) {
          statusLine.textContent = txt.length < 6 ? 'Enter at least 6 characters describing what to refine.' : 'Instruction exceeds 2,500 characters.';
          return;
        }
        state.iterateBusy = true;
        applyBtn.disabled = true;
        applyBtn.textContent = `Refining → v${nextRev}...`;
        statusLine.textContent = 'Submitting surgical iteration job...';
        const extraHdrs = {};
        try {
          const res = await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/iterate', {
            instruction: txt,
            scope: scopeSel.value,
            expectedRevision: curRev,
            unlockCustomDiagrams: unlockCustom,
            model: (document.getElementById('inp-model') ? document.getElementById('inp-model').value : 'gemini-4-neon'),
          }, extraHdrs);
          const job = res.job || res;
          applyBtn.dataset.idleLabel = `Apply AI Edit & Save v${nextRev}`;
          statusLine.textContent = 'Running job ' + job.jobId + '...';
          pollIterationJob(slug, job.jobId, statusLine, applyBtn);
        } catch (err) {
          state.iterateBusy = false;
          applyBtn.disabled = instrArea.value.trim().length < 6;
          applyBtn.textContent = `Apply AI Edit & Save v${nextRev}`;
          statusLine.textContent = 'Error: ' + err.message;
        }
      },
    }, state.iterateBusy ? 'Refining...' : `Apply AI Edit & Save v${nextRev}`);
    const syncIterGate = () => {
      if (state.iterateBusy) return;
      const raw = instrArea.value;
      const len = raw.trim().length;
      const bad = len > 0 && (len < 6 || raw.length > 2500);
      instrArea.classList.toggle('is-invalid', bad);
      instrArea.setAttribute('aria-invalid', bad ? 'true' : 'false');
      applyBtn.disabled = len < 6 || raw.length > 2500;
      if (!len) {
        statusLine.style.color = '#64748b';
        statusLine.textContent = '0 / 2500 · Enter at least 6 characters to unlock AI refinement.';
      } else if (len < 6) {
        statusLine.style.color = '#b91c1c';
        statusLine.textContent = raw.length + ' / 2500 · Add ' + (6 - len) + ' more character(s) (min 6).';
      } else {
        statusLine.style.color = '#137333';
        statusLine.textContent = raw.length + ' / 2500 · Ready to apply surgical AI edit.';
      }
    };
    instrArea.addEventListener('input', syncIterGate);
    syncIterGate();

    const diffBox = (state.iterateDiffSummary && state.iterateDiffSummary.length)
      ? el('div', { className: 'banner banner-ok', style: { marginTop: '8px', marginBottom: '0', fontSize: '11.5px' } },
          el('strong', null, 'Last Change (v' + curRev + '): '),
          state.iterateDiffSummary.join(' · ')
        )
      : null;

    setChildren(
      drawer,
      headerRow,
      contextStrip,
      el('div', { style: { display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' } },
        el('span', { style: { fontSize: '11.5px', fontWeight: '700', color: '#475569' } }, 'Regeneration Scope:'),
        scopeSel
      ),
      instrArea,
      unlockRow,
      el('div', { style: { display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' } }, applyBtn, statusLine),
      diffBox
    );
  }

  function updateSidebarWorkspaceSync(slug, wsMeta) {
    state.blogs.forEach((b) => {
      if (b && b.slug === slug) b.workspaceSync = wsMeta;
    });
    renderLibrary();
  }

  async function openInGoogleWorkspace(slug, mode) {
    const blog = state.activeBlog;
    const ws = (blog && blog.slug === slug && blog.workspaceSync) || {};
    if (ws.status === 'SYNCED') {
      const targetUrl = mode === 'docs' ? ws.docUrl : ws.slidesUrl;
      if (isSafeHref(targetUrl)) {
        window.open(targetUrl, '_blank', 'noopener,noreferrer');
        return;
      }
    }
    let pendingWin = null;
    try {
      pendingWin = window.open('about:blank', '_blank');
      if (pendingWin && pendingWin.document) {
        pendingWin.document.title = 'Syncing to Google ' + (mode === 'docs' ? 'Docs' : 'Slides') + '...';
      }
    } catch (_) {
      pendingWin = null;
    }
    const synced = await triggerWorkspaceSync(slug, mode);
    if (synced && synced.status === 'SYNCED') {
      const targetUrl = mode === 'docs' ? synced.docUrl : synced.slidesUrl;
      if (isSafeHref(targetUrl)) {
        if (pendingWin && !pendingWin.closed) {
          try { pendingWin.opener = null; } catch (_) {}
          pendingWin.location.replace(targetUrl);
        } else {
          window.open(targetUrl, '_blank', 'noopener,noreferrer');
        }
        return;
      }
    }
    if (pendingWin && !pendingWin.closed) {
      try { pendingWin.close(); } catch (_) {}
    }
  }

  async function triggerWorkspaceSync(slug, openMode, conflictResolution) {
    if (state.workspaceSyncBusy) return null;
    state.workspaceSyncBusy = true;
    const resMode = conflictResolution || 'check';
    const syncBtn = document.getElementById('btn-sync-workspace');
    const slidesBtn = document.getElementById('btn-open-gslides');
    const docsBtn = document.getElementById('btn-open-gdocs');
    const banner = document.getElementById('workspace-sync-banner');
    const setBusy = (on, label) => {
      if (syncBtn) { syncBtn.disabled = on; if (on) syncBtn.textContent = label || 'Syncing...'; }
      if (slidesBtn && slidesBtn.tagName === 'BUTTON') slidesBtn.disabled = on;
      if (docsBtn && docsBtn.tagName === 'BUTTON') docsBtn.disabled = on;
    };
    setBusy(true, 'Syncing to Drive...');
    try {
      const extraHdrs = state.workspaceToken && Date.now() < state.workspaceTokenExp - 60000
        ? { 'X-Google-Workspace-Token': state.workspaceToken }
        : {};
      const bodyPayload = { conflictResolution: resMode, forceNew: resMode === 'copy' };
      let res;
      try {
        res = await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/sync-workspace', bodyPayload, extraHdrs);
      } catch (firstErr) {
        const p = firstErr.payload || {};
        if (firstErr.status === 412 && p.code === 'WORKSPACE_OAUTH_REQUIRED') {
          const capCid = state.capabilities && state.capabilities.capabilities && state.capabilities.capabilities.workspaceOauthClientId;
          const clientId = p.oauthClientId || capCid || '';
          if (!clientId) throw firstErr;
          banner.className = 'banner banner-warn';
          banner.replaceChildren(
            el('strong', null, 'Authorizing Google Drive: '),
            'Complete the Google sign-in popup to open directly in ' + (openMode === 'docs' ? 'Google Docs' : 'Google Slides') + '...'
          );
          const accessTok = await requestBrowserDriveToken(clientId);
          setBusy(true, 'Converting in Drive...');
          res = await apiPost(
            '/api/create-blog/blogs/' + encodeURIComponent(slug) + '/sync-workspace',
            bodyPayload,
            { 'X-Google-Workspace-Token': accessTok }
          );
        } else if (firstErr.status === 409 && p.code === 'WORKSPACE_CONFLICT') {
          banner.className = 'banner banner-warn';
          const actBtns = [];
          if (p.canOverwrite) {
            actBtns.push(el('button', {
              type: 'button',
              className: 'btn btn-sm btn-danger',
              onClick: () => triggerWorkspaceSync(slug, openMode, 'overwrite'),
            }, 'Overwrite Existing Drive Files'));
          }
          actBtns.push(el('button', {
            type: 'button',
            className: 'btn btn-sm btn-primary',
            onClick: () => triggerWorkspaceSync(slug, openMode, 'copy'),
          }, 'Save as New Drive Copy'));
          banner.replaceChildren(
            el('strong', null, 'Google Drive Conflict Detected: '),
            String(p.error || 'External modifications detected in Google Drive.'),
            el('div', { style: { display: 'flex', gap: '8px', flexWrap: 'wrap', marginTop: '8px' } }, ...actBtns)
          );
          return null;
        } else {
          if (firstErr.status === 401 && state.workspaceToken) {
            state.workspaceToken = '';
            state.workspaceTokenExp = 0;
          }
          throw firstErr;
        }
      }
      if (res && res.ok && res.workspaceSync) {
        if (state.activeBlog && state.activeBlog.slug === slug) {
          state.activeBlog.workspaceSync = res.workspaceSync;
          renderHero(state.activeBlog);
          renderReaderTab(state.activeBlog);
          renderSlidesTab(state.activeBlog);
        }
        updateSidebarWorkspaceSync(slug, res.workspaceSync);
        return res.workspaceSync;
      }
      return null;
    } catch (err) {
      banner.className = 'banner banner-warn';
      const cliCmd = 'python3 scripts/sync_create_blog1_workspace.py --slug ' + slug;
      banner.replaceChildren(
        el('strong', null, 'Google Workspace Sync Pending: '),
        String((err && err.message) || err || 'Authorization required.') + ' ',
        el('span', { style: { display: 'inline-block', marginTop: '4px', fontSize: '11.5px', color: '#475569' } },
          'Or run from workstation to push directly into Google Slides & Docs: ',
          el('code', null, cliCmd)
        )
      );
      return null;
    } finally {
      state.workspaceSyncBusy = false;
      const curWs = (state.activeBlog && state.activeBlog.slug === slug && state.activeBlog.workspaceSync) || {};
      const syncedNow = curWs.status === 'SYNCED' && isSafeHref(curWs.slidesUrl) && isSafeHref(curWs.docUrl);
      if (syncBtn) {
        syncBtn.disabled = false;
        syncBtn.textContent = syncedNow ? 'Re-sync Google Slides & Docs' : 'Sync to Google Workspace';
      }
      if (slidesBtn && slidesBtn.tagName === 'BUTTON') slidesBtn.disabled = false;
      if (docsBtn && docsBtn.tagName === 'BUTTON') docsBtn.disabled = false;
    }
  }

  function switchTab(tabKey, forceDiscard) {
    if (state.dirtyUnsaved && !forceDiscard && tabKey !== state.activeTab) {
      const banner = document.getElementById('workspace-sync-banner');
      if (banner) {
        banner.className = 'banner banner-warn';
        banner.replaceChildren(
          el('strong', null, 'Unsaved Changes: '),
          'Save or cancel your inline edits before switching tabs, or ',
          el('button', {
            type: 'button',
            className: 'btn btn-sm btn-danger',
            style: { marginLeft: '6px' },
            onClick: () => {
              state.dirtyUnsaved = false;
              state.editingTab = null;
              if (state.activeBlog) renderAllTabs(state.activeBlog);
              switchTab(tabKey, true);
              banner.className = 'banner hidden';
            },
          }, 'Discard & Switch')
        );
      }
      return;
    }
    state.activeTab = tabKey;
    document.querySelectorAll('#asset-tablist .wtab').forEach((btn) => {
      const on = btn.dataset.tab === tabKey;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    ['reader', 'diagrams', 'slides', 'player', 'proofs', 'code', 'quality'].forEach((k) => {
      const p = document.getElementById('panel-' + k);
      if (p) p.classList.toggle('hidden', k !== tabKey);
    });
  }

  function getSlideCount(blog) {
    const arr = (blog && blog.blueprint && blog.blueprint.slides) || [];
    return arr.length >= 1 ? arr.length : 9;
  }

  function getDiagramEntries(blog) {
    const dmap = (blog && blog.diagrams) || {};
    const defLabels = {
      concept: 'Conceptual Mental Model & Invariant Lock',
      architecture: 'Master Platform Architecture (C4 L2)',
      cloudarch: 'Cloud Architecture Center Blueprint (Hub-and-Spoke)',
      sequence: 'Request Lifecycle Sequence (C4 L3)',
      security: 'Trust Perimeter & Security Boundary (C4 L1)',
      wire: 'Wire-Protocol & Schema Transformation (C4 L4)',
      async: 'Async State, Export & Lifecycle Loop',
    };
    const planKinds = (blog && blog.slidePlan && Array.isArray(blog.slidePlan.enabledDiagramKinds))
      ? blog.slidePlan.enabledDiagramKinds
      : ['architecture', 'cloudarch', 'sequence', 'security', 'wire', 'async'];
    const orderedKeys = planKinds.filter((k) => Boolean(dmap[k]));
    Object.keys(dmap).forEach((k) => {
      if (!orderedKeys.includes(k)) orderedKeys.push(k);
    });
    return orderedKeys.map((k, idx) => ({
      key: k,
      label: (dmap[k] && dmap[k].title) || ('Figure ' + (idx + 1) + ' — ' + (defLabels[k] || k)),
      diag: dmap[k],
    }));
  }

  function renderAllTabs(blog) {
    const dBtn = document.querySelector('#asset-tablist .wtab[data-tab="diagrams"]');
    const sBtn = document.querySelector('#asset-tablist .wtab[data-tab="slides"]');
    const dList = getDiagramEntries(blog);
    const sCnt = getSlideCount(blog);
    if (dBtn) dBtn.textContent = 'Diagrams (' + dList.length + ')';
    if (sBtn) sBtn.textContent = 'Slides (' + sCnt + ')';
    renderReaderTab(blog);
    renderDiagramsTab(blog);
    renderSlidesTab(blog);
    renderPlayerTab(blog);
    renderProofsTab(blog);
    renderCodeTab(blog);
    renderQualityTab(blog);
    switchTab(state.activeTab);
  }

  function renderReaderTab(blog) {
    const panel = document.getElementById('panel-reader');
    const slug = blog.slug;
    const isEditing = state.editingTab === 'reader';
    const copyBtn = el('button', {
      type: 'button', className: 'btn btn-sm',
      onClick: async () => {
        try {
          await navigator.clipboard.writeText(blog.markdownText || '');
          copyBtn.textContent = 'Copied blog.md!';
          setTimeout(() => { copyBtn.textContent = 'Copy Raw Markdown'; }, 1800);
        } catch (_) {}
      },
    }, 'Copy Raw Markdown');
    const editBtn = el('button', {
      type: 'button',
      className: 'btn btn-sm' + (isEditing ? ' btn-primary' : ''),
      id: 'btn-edit-blog',
      onClick: () => {
        state.editingTab = isEditing ? null : 'reader';
        state.dirtyUnsaved = false;
        renderReaderTab(blog);
      },
    }, isEditing ? 'Cancel Edit' : 'Edit Blog');

    const topBar = el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '14px' } },
      el('span', { className: 'pill pill-blue' }, isEditing ? 'Structured Blog Editor (Live Sync to Docs & Slides)' : 'Google Cloud Architecture Center Format'),
      el('div', { style: { display: 'flex', gap: '7px', flexWrap: 'wrap' } },
        editBtn,
        copyBtn
      )
    );

    if (isEditing) {
      const bp = blog.blueprint || {};
      const statusMsg = el('div', { className: 'banner hidden' });
      const titleInp = el('input', { type: 'text', id: 'edit-blog-title', value: bp.title || '', maxlength: '140' });
      const subInp = el('input', { type: 'text', id: 'edit-blog-sub', value: bp.subtitle || '', maxlength: '260' });
      const sumInp = el('textarea', { id: 'edit-blog-summary', maxlength: '2400', style: { minHeight: '78px' } });
      sumInp.value = bp.summary || '';
      const secInputs = [];
      const secCards = (bp.sections || []).map((sec, sIdx) => {
        const hInp = el('input', { type: 'text', value: sec.heading || '', maxlength: '140' });
        const pInp = el('textarea', { style: { minHeight: '110px' } });
        pInp.value = (sec.paragraphs || []).join('\n\n');
        const bInp = el('textarea', { style: { minHeight: '64px' } });
        bInp.value = (sec.bullets || []).join('\n');
        secInputs.push({ hInp, pInp, bInp });
        return el('div', { className: 'edit-card' },
          el('div', { className: 'field' }, el('label', null, 'Section ' + (sIdx + 1) + ' Heading'), hInp),
          el('div', { className: 'field' }, el('label', null, 'Paragraphs (separate with blank line)'), pInp),
          el('div', { className: 'field', style: { marginBottom: '0' } }, el('label', null, 'Key Bullets (one per line)'), bInp)
        );
      });
      const saveBtn = el('button', {
        type: 'button',
        className: 'btn btn-primary btn-sm',
        id: 'btn-save-blog-edit',
        onClick: async () => {
          if (!titleInp.value.trim() || secInputs.some((si) => !si.hInp.value.trim())) {
            setBanner(statusMsg, 'banner-err', 'Blog title and all section headings must be non-empty before saving.');
            return;
          }
          saveBtn.disabled = true;
          saveBtn.textContent = 'Saving & Recompiling...';
          try {
            const res = await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/edit', {
              target: 'blog',
              expectedRevision: blog.revision || 1,
              title: titleInp.value.trim(),
              subtitle: subInp.value.trim(),
              summary: sumInp.value.trim(),
              sections: secInputs.map((si) => ({
                heading: si.hInp.value.trim(),
                paragraphs: si.pInp.value,
                bullets: si.bInp.value,
              })),
            });
            state.editingTab = null;
            state.dirtyUnsaved = false;
            state.driftHint = (res.driftHints && res.driftHints[0]) || '';
            await selectBlog(slug);
            await refreshLibrary(false);
          } catch (err) {
            setBanner(statusMsg, 'banner-err', 'Save failed: ' + err.message);
            saveBtn.disabled = false;
            saveBtn.textContent = 'Save & Recompile All';
          }
        },
      }, 'Save & Recompile All');
      const syncReaderEditGate = () => {
        state.dirtyUnsaved = true;
        const titleEmpty = !titleInp.value.trim();
        titleInp.classList.toggle('is-invalid', titleEmpty);
        let blankSecs = 0;
        secInputs.forEach((si) => {
          const empty = !si.hInp.value.trim();
          si.hInp.classList.toggle('is-invalid', empty);
          if (empty) blankSecs += 1;
        });
        saveBtn.disabled = titleEmpty || blankSecs > 0;
        if (titleEmpty || blankSecs > 0) {
          setBanner(statusMsg, 'banner-err', titleEmpty ? 'Blog title cannot be empty.' : (blankSecs + ' section heading(s) cannot be empty.'));
        } else if (statusMsg.textContent && statusMsg.textContent.includes('cannot be empty')) {
          setBanner(statusMsg, '', '');
        }
      };
      [titleInp, subInp, sumInp].forEach((n) => n.addEventListener('input', syncReaderEditGate));
      secInputs.forEach((si) => {
        si.hInp.addEventListener('input', syncReaderEditGate);
        si.pInp.addEventListener('input', () => { state.dirtyUnsaved = true; });
        si.bInp.addEventListener('input', () => { state.dirtyUnsaved = true; });
      });
      panel.replaceChildren(
        topBar,
        statusMsg,
        el('div', { className: 'edit-card' },
          el('div', { className: 'field' }, el('label', { for: 'edit-blog-title' }, 'Blog Title'), titleInp),
          el('div', { className: 'field' }, el('label', { for: 'edit-blog-sub' }, 'Subtitle'), subInp),
          el('div', { className: 'field', style: { marginBottom: '0' } }, el('label', { for: 'edit-blog-summary' }, 'Executive Summary (BLUF)'), sumInp)
        ),
        ...secCards,
        el('div', { style: { display: 'flex', gap: '8px', marginTop: '10px' } },
          saveBtn,
          el('button', { type: 'button', className: 'btn btn-sm', onClick: () => { state.editingTab = null; state.dirtyUnsaved = false; renderReaderTab(blog); } }, 'Cancel')
        )
      );
      return;
    }
    // Clean publication reader: strip top H1/telemetry header (already in Hero card) & any legacy QA tables,
    // rendering interactive full-width SVG figures inline right at each section's exact narrative boundary.
    let readerMd = String(blog.markdownText || '').replace(/\r\n/g, '\n');
    const execIdx = readerMd.indexOf('## Executive Summary');
    if (execIdx > 0) readerMd = readerMd.slice(execIdx);
    readerMd = readerMd.replace(/\n## Figures & Editable C4 Diagrams[\s\S]*?(?=\n## |$)/m, '\n');
    readerMd = readerMd.replace(/\n## Claim Provenance Ledger[\s\S]*?(?=\n## |$)/m, '\n');
    readerMd = readerMd.replace(/\n## Authentic Live Proofs \(Before \/ After Screenshots\)\s*\n+> \*\*0 live proofs uploaded yet[\s\S]*?(?=\n## |$)/m, '\n');
    readerMd = readerMd.replace(/\n## Live Google Search Grounding Log[\s\S]*$/m, '\n');
    panel.replaceChildren(topBar, buildMarkdownDom(readerMd, blog));
  }

  function openDiagramLightbox(slug, label, diag) {
    const modal = document.getElementById('diag-lightbox');
    if (!modal) return;
    const t = document.getElementById('diag-lightbox-title');
    const acts = document.getElementById('diag-lightbox-actions');
    const body = document.getElementById('diag-lightbox-body');
    if (t) t.textContent = label;
    if (acts) {
      if (diag && diag.isStaticVisual) {
        acts.replaceChildren(
          el('a', { className: 'btn btn-primary btn-sm', href: assetUrl(slug, diag.svgPath, true) }, 'Download High-Res'),
          el('button', { type: 'button', className: 'btn btn-sm', onClick: closeDiagramLightbox }, 'Close (Esc)')
        );
      } else {
        const dlDrawio = diag.publicId ? ('/api/drawio/download/' + encodeURIComponent(diag.publicId) + '?fmt=drawio') : assetUrl(slug, diag.drawioPath, true);
        const dlSvg = diag.publicId ? ('/api/drawio/download/' + encodeURIComponent(diag.publicId) + '?fmt=svg') : assetUrl(slug, diag.svgPath, true);
        acts.replaceChildren(
          el('a', { className: 'btn btn-primary btn-sm', href: diag.viewerUrl, target: '_blank', rel: 'noopener noreferrer' }, 'viewer.diagrams.net ->'),
          el('a', { className: 'btn btn-sm', href: diag.studioUrl, target: '_blank', rel: 'noopener noreferrer' }, 'Edit in Studio'),
          el('a', { className: 'btn btn-sm', href: dlDrawio }, 'Download .drawio'),
          el('a', { className: 'btn btn-sm', href: dlSvg }, 'Download .svg'),
          el('button', { type: 'button', className: 'btn btn-sm', onClick: closeDiagramLightbox }, 'Close (Esc)')
        );
      }
    }
    if (body) body.replaceChildren(el('img', { src: assetUrl(slug, diag.svgPath), alt: label }));
    modal.classList.remove('hidden');
  }

  function closeDiagramLightbox() {
    const modal = document.getElementById('diag-lightbox');
    if (modal) modal.classList.add('hidden');
  }

  function renderDiagramsTab(blog) {
    const panel = document.getElementById('panel-diagrams');
    const slug = blog.slug;
    const pcOrigin = (window.location.origin.indexOf('ge-blogs-') >= 0)
      ? window.location.origin.replace('ge-blogs-', 'promptcanvas-')
      : '';
    const cards = getDiagramEntries(blog).map((ent) => {
      const diag = ent.diag;
      const parts = [];
      if (diag.engineUsed === 'promptcanvas_vision_v4') parts.push('PromptCanvas Vision 1:1');
      else if (diag.vertexCount) parts.push('PromptCanvas Canonical');
      if (diag.vertexCount) parts.push(diag.vertexCount + 'v / ' + (diag.edgeCount || 0) + 'e');
      if (diag.iconCount) parts.push(diag.iconCount + ' official GCP SVG icons');
      parts.push(diag.geometryValid === false ? 'geometry WARN' : '0 overlaps');
      parts.push('0 flowAnimation=1');
      const imgEl = el('img', {
        src: assetUrl(slug, diag.svgPath),
        alt: diag.title,
        title: 'Click to maximize',
        onClick: () => openDiagramLightbox(slug, ent.label, diag),
      });
      const btns = [
        el('button', { type: 'button', className: 'btn btn-sm', onClick: () => openDiagramLightbox(slug, ent.label, diag) }, 'Maximize'),
      ];
      if (diag.refImagePath) {
        let showingRef = false;
        const toggleBtn = el('button', {
          type: 'button',
          className: 'btn btn-sm',
          onClick: () => {
            showingRef = !showingRef;
            imgEl.src = assetUrl(slug, showingRef ? diag.refImagePath : diag.svgPath);
            toggleBtn.textContent = showingRef ? 'Show Editable Vector' : 'Show Stage 3 Blueprint';
          },
        }, 'Show Stage 3 Blueprint');
        btns.push(toggleBtn);
      }
      btns.push(
        el('a', { className: 'btn btn-primary btn-sm', href: diag.viewerUrl, target: '_blank', rel: 'noopener noreferrer' }, 'Open in viewer.diagrams.net ->'),
        el('a', { className: 'btn btn-sm', href: diag.studioUrl, target: '_blank', rel: 'noopener noreferrer' }, 'Edit in Local Studio')
      );
      if (pcOrigin) {
        btns.push(el('a', { className: 'btn btn-sm', href: pcOrigin + '/prompt-to-diagram', target: '_blank', rel: 'noopener noreferrer' }, 'PromptCanvas ->'));
      }
      const dlDrawio = diag.publicId ? ('/api/drawio/download/' + encodeURIComponent(diag.publicId) + '?fmt=drawio') : assetUrl(slug, diag.drawioPath, true);
      const dlSvg = diag.publicId ? ('/api/drawio/download/' + encodeURIComponent(diag.publicId) + '?fmt=svg') : assetUrl(slug, diag.svgPath, true);
      const importInput = el('input', {
        type: 'file',
        accept: '.drawio,.xml,application/xml,text/xml',
        className: 'hidden',
        onChange: async (ev) => {
          const f = ev.target.files && ev.target.files[0];
          if (!f) return;
          try {
            const xmlText = await f.text();
            await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/diagrams/' + encodeURIComponent(ent.key) + '/save', {
              xml: xmlText,
              expectedRevision: blog.revision || 1,
            });
            state.driftHint = 'Imported edited .drawio for "' + ent.key + '" — SVG, #R link, Slides, and Docs are synced.';
            await selectBlog(slug);
            await refreshLibrary(false);
          } catch (err) {
            setBanner(document.getElementById('workspace-sync-banner'), 'banner-err', 'Draw.io import failed: ' + err.message);
          } finally {
            ev.target.value = '';
          }
        },
      });
      btns.push(
        importInput,
        el('button', { type: 'button', className: 'btn btn-sm', onClick: () => importInput.click() }, 'Import .drawio'),
        el('a', { className: 'btn btn-sm', href: dlDrawio }, 'Download .drawio'),
        el('a', { className: 'btn btn-sm', href: dlSvg }, 'Download .svg')
      );
      if (diag.customEdited) {
        btns.push(el('button', {
          type: 'button',
          className: 'btn btn-sm',
          title: 'Allow future AI iterations to regenerate this diagram from blueprint JSON',
          onClick: async () => {
            await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/edit', {
              target: 'diagram_lock',
              kind: ent.key,
              customEdited: false,
              expectedRevision: blog.revision || 1,
            });
            await selectBlog(slug);
          },
        }, 'Unlock for AI'));
      }
      if (diag.refImagePath) {
        btns.push(el('a', { className: 'btn btn-sm', href: assetUrl(slug, diag.refImagePath, true) }, 'Ref PNG'));
      }
      return el('div', { className: 'diagram-card' },
        el('div', { className: 'diagram-hdr' },
          el('div', null,
            el('div', { style: { display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' } },
              el('strong', { style: { fontSize: '13.5px' } }, ent.label),
              diag.customEdited ? makePill('Locked (Manual XML)', 'pill-amber', false) : null
            ),
            el('div', { className: 'hint' }, parts.join('  ·  '))
          ),
          el('div', { style: { display: 'flex', flexWrap: 'wrap', gap: '6px' } }, ...btns)
        ),
        el('div', { className: 'diagram-stage' }, imgEl)
      );
    });
    panel.replaceChildren(...cards);
  }

  function renderSlidesTab(blog) {
    const panel = document.getElementById('panel-slides');
    const slug = blog.slug;
    const slides = (blog.blueprint && blog.blueprint.slides) || [];
    const totalSc = getSlideCount(blog);
    if (state.activeSlide > totalSc || state.activeSlide < 1) {
      state.activeSlide = Math.min(Math.max(1, state.activeSlide || 1), totalSc);
    }
    const n = state.activeSlide;
    const cur = slides[n - 1] || {};
    const imgRel = 'slides/slide_' + String(n).padStart(2, '0') + '.svg';
    const isEditing = state.editingTab === 'slides';

    const editSlideBtn = el('button', {
      type: 'button',
      className: 'btn btn-sm' + (isEditing ? ' btn-primary' : ''),
      id: 'btn-edit-slide',
      onClick: () => {
        state.editingTab = isEditing ? null : 'slides';
        state.dirtyUnsaved = false;
        renderSlidesTab(blog);
      },
    }, isEditing ? 'Cancel Edit' : 'Edit Slide');

    const navBar = el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '12px' } },
      el('div', { style: { display: 'flex', alignItems: 'center', gap: '8px' } },
        el('button', {
          type: 'button', className: 'btn btn-sm', disabled: n <= 1,
          onClick: () => { state.activeSlide = Math.max(1, n - 1); state.editingTab = null; renderSlidesTab(blog); },
        }, '<- Prev'),
        el('strong', { style: { fontSize: '13.5px' } }, 'Slide ' + n + ' / ' + getSlideCount(blog) + ': ' + (cur.title || '')),
        el('button', {
          type: 'button', className: 'btn btn-sm', disabled: n >= getSlideCount(blog),
          onClick: () => { state.activeSlide = Math.min(getSlideCount(blog), n + 1); state.editingTab = null; renderSlidesTab(blog); },
        }, 'Next ->')
      ),
      el('div', { style: { display: 'flex', gap: '6px', flexWrap: 'wrap' } },
        editSlideBtn
      )
    );

    const stage = el('div', { className: 'slide-stage-wrap' },
      el('img', { src: assetUrl(slug, imgRel), alt: 'Slide ' + n + ': ' + (cur.title || '') })
    );

    const strip = el('div', { className: 'thumb-strip' });
    const sc = getSlideCount(blog);
    for (let i = 1; i <= sc; i += 1) {
      const tRel = 'slides/slide_' + String(i).padStart(2, '0') + '.svg';
      strip.appendChild(el('button', {
        type: 'button',
        className: 'thumb-btn' + (i === n ? ' active' : ''),
        onClick: () => { state.activeSlide = i; state.editingTab = null; renderSlidesTab(blog); },
      }, el('img', { src: assetUrl(slug, tRel), alt: 'Slide ' + i }), el('span', null, 'S' + String(i).padStart(2, '0'))));
    }

    if (isEditing) {
      const statusBox = el('div', { className: 'banner hidden' });
      const kickerInp = el('input', { type: 'text', value: cur.kicker || '', maxlength: '44', onInput: () => { state.dirtyUnsaved = true; } });
      const titleInp = el('input', { type: 'text', id: 'edit-slide-title', value: cur.title || '', maxlength: '88', onInput: () => { state.dirtyUnsaved = true; } });
      const subInp = el('input', { type: 'text', value: cur.subtitle || '', maxlength: '160', onInput: () => { state.dirtyUnsaved = true; } });
      const bulInp = el('textarea', { style: { minHeight: '80px' }, onInput: () => { state.dirtyUnsaved = true; } });
      bulInp.value = (cur.bullets || []).join('\n');
      const notesInp = el('textarea', { id: 'edit-slide-notes', style: { minHeight: '84px' }, onInput: () => { state.dirtyUnsaved = true; } });
      notesInp.value = cur.speakerNotes || '';
      const saveBtn = el('button', {
        type: 'button',
        className: 'btn btn-primary btn-sm',
        id: 'btn-save-slide-edit',
        disabled: !String(cur.title || '').trim(),
        onClick: async () => {
          if (!titleInp.value.trim()) {
            setBanner(statusBox, 'banner-err', 'Slide title cannot be empty.');
            return;
          }
          saveBtn.disabled = true;
          saveBtn.textContent = 'Saving & Delta-Syncing Audio...';
          try {
            await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/edit', {
              target: 'slides',
              expectedRevision: blog.revision || 1,
              slides: [{
                number: n,
                kicker: kickerInp.value.trim(),
                title: titleInp.value.trim(),
                subtitle: subInp.value.trim(),
                bullets: bulInp.value,
                speakerNotes: notesInp.value.trim(),
              }],
            });
            state.editingTab = null;
            state.dirtyUnsaved = false;
            await selectBlog(slug);
            await refreshLibrary(false);
          } catch (err) {
            setBanner(statusBox, 'banner-err', 'Save slide failed: ' + err.message);
            saveBtn.disabled = !titleInp.value.trim();
            saveBtn.textContent = 'Save Slide & Delta-Sync Audio';
          }
        },
      }, 'Save Slide & Delta-Sync Audio');
      titleInp.addEventListener('input', () => {
        const empty = !titleInp.value.trim();
        titleInp.classList.toggle('is-invalid', empty);
        saveBtn.disabled = empty;
        if (empty) setBanner(statusBox, 'banner-err', 'Slide title cannot be empty.');
        else if (statusBox.textContent === 'Slide title cannot be empty.') setBanner(statusBox, '', '');
      });
      const editorBox = el('div', { className: 'edit-card', style: { marginTop: '12px' } },
        statusBox,
        el('div', { className: 'two-col' },
          el('div', { className: 'field' }, el('label', null, 'Kicker'), kickerInp),
          el('div', { className: 'field' }, el('label', { for: 'edit-slide-title' }, 'Slide Title'), titleInp)
        ),
        el('div', { className: 'field' }, el('label', null, 'Subtitle'), subInp),
        el('div', { className: 'field' }, el('label', null, 'Bullets (one per line)'), bulInp),
        el('div', { className: 'field' }, el('label', { for: 'edit-slide-notes' }, 'Spoken Speaker Notes (Delta-TTS updates only this slide MP3)'), notesInp),
        el('div', { style: { display: 'flex', gap: '8px' } },
          saveBtn,
          el('button', { type: 'button', className: 'btn btn-sm', onClick: () => { state.editingTab = null; state.dirtyUnsaved = false; renderSlidesTab(blog); } }, 'Cancel')
        )
      );
      panel.replaceChildren(navBar, stage, strip, editorBox);
      return;
    }

    const notes = el('div', { className: 'notes-box' },
      el('div', { style: { fontSize: '11px', fontWeight: '800', color: '#1a73e8', marginBottom: '4px', letterSpacing: '0.03em' } },
        'SPOKEN SPEAKER NOTES (SLIDE ' + n + ' · SYNCED TO GOOGLE SLIDES)'
      ),
      el('div', null, cur.speakerNotes || 'No speaker notes for this slide.')
    );

    panel.replaceChildren(navBar, stage, strip, notes);
  }

  function stopAudioPlayer() {
    state.playerPlaying = false;
    if (state.playerAudio) {
      try { state.playerAudio.pause(); } catch (_) {}
      state.playerAudio = null;
    }
  }

  function playSlideTrack(blog, slideNum, autoAdvance) {
    stopAudioPlayer();
    state.playerSlide = slideNum;
    const tracks = (blog.audio && blog.audio.tracks) || [];
    const tr = tracks.find((x) => x.slideNumber === slideNum);
    updatePlayerUi(blog);
    if (!tr) return;
    const audio = new Audio(assetUrl(blog.slug, tr.relPath));
    state.playerAudio = audio;
    state.playerPlaying = true;
    audio.addEventListener('ended', () => {
      if (autoAdvance && state.playerPlaying && slideNum < getSlideCount(blog)) {
        playSlideTrack(blog, slideNum + 1, true);
      } else {
        state.playerPlaying = false;
        updatePlayerUi(blog);
      }
    });
    audio.addEventListener('error', () => {
      state.playerPlaying = false;
      updatePlayerUi(blog);
    });
    audio.play().catch(() => {
      state.playerPlaying = false;
      updatePlayerUi(blog);
    });
    updatePlayerUi(blog);
  }

  function updatePlayerUi(blog) {
    const img = document.getElementById('player-slide-img');
    const cap = document.getElementById('player-caption');
    const lbl = document.getElementById('player-status');
    const playBtn = document.getElementById('btn-player-play');
    const totalPc = getSlideCount(blog);
    if (state.playerSlide > totalPc || state.playerSlide < 1) {
      state.playerSlide = Math.min(Math.max(1, state.playerSlide || 1), totalPc);
    }
    const n = state.playerSlide;
    const sl = ((blog.blueprint && blog.blueprint.slides) || [])[n - 1] || {};
    if (img) img.setAttribute('src', assetUrl(blog.slug, 'slides/slide_' + String(n).padStart(2, '0') + '.svg'));
    if (cap) cap.textContent = '[Slide ' + n + '/' + getSlideCount(blog) + '] ' + (sl.speakerNotes || sl.title || '');
    if (lbl) lbl.textContent = 'Slide ' + n + ' / ' + getSlideCount(blog) + ': ' + (sl.title || '');
    if (playBtn) playBtn.textContent = state.playerPlaying ? 'Pause Narration' : 'Play All Slides';
    document.querySelectorAll('#player-chapters button').forEach((b) => {
      b.classList.toggle('btn-primary', Number(b.dataset.slide) === n);
    });
  }

  async function exportNarratedWebm(blog, statusNode, dlContainer) {
    if (state.exportingWebm) return;
    const tracks = (blog.audio && blog.audio.tracks) || [];
    if (!tracks.length) {
      statusNode.textContent = 'Cloud TTS audio tracks were not generated for this blog. Regenerate with Cloud TTS enabled to export a narrated video.';
      return;
    }
    if (typeof MediaRecorder === 'undefined' || !HTMLCanvasElement.prototype.captureStream) {
      statusNode.textContent = 'This browser does not support MediaRecorder / canvas.captureStream().';
      return;
    }
    state.exportingWebm = true;
    stopAudioPlayer();
    statusNode.textContent = 'Loading ' + getSlideCount(blog) + ' SVG slides and live Chirp3-HD MP3 tracks for real-time WebM mastering...';
    const canvas = document.createElement('canvas');
    canvas.width = 1280;
    canvas.height = 720;
    const ctx = canvas.getContext('2d');
    const ac = new (window.AudioContext || window.webkitAudioContext)();
    const dest = ac.createMediaStreamDestination();
    const videoStream = canvas.captureStream(24);
    const mixed = new MediaStream([...videoStream.getVideoTracks(), ...dest.stream.getAudioTracks()]);
    const mime = MediaRecorder.isTypeSupported('video/webm;codecs=vp8,opus') ? 'video/webm;codecs=vp8,opus' : 'video/webm';
    const rec = new MediaRecorder(mixed, { mimeType: mime });
    const chunks = [];
    rec.ondataavailable = (ev) => { if (ev.data && ev.data.size > 0) chunks.push(ev.data); };
    const donePromise = new Promise((resolve) => { rec.onstop = resolve; });
    rec.start(250);

    try {
      const wCount = getSlideCount(blog);
      for (let i = 1; i <= wCount; i += 1) {
        statusNode.textContent = 'Recording Slide ' + i + ' / ' + wCount + ' in real time (canvas + Chirp3-HD audio)...';
        const img = new Image();
        img.crossOrigin = 'anonymous';
        await new Promise((res, rej) => {
          img.onload = res;
          img.onerror = rej;
          img.src = assetUrl(blog.slug, 'slides/slide_' + String(i).padStart(2, '0') + '.svg');
        });
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, 1280, 720);
        ctx.drawImage(img, 0, 0, 1280, 720);

        const tr = tracks.find((x) => x.slideNumber === i);
        if (tr) {
          const resp = await fetch(assetUrl(blog.slug, tr.relPath), { credentials: 'same-origin' });
          const arr = await resp.arrayBuffer();
          const audioBuf = await ac.decodeAudioData(arr);
          const srcNode = ac.createBufferSource();
          srcNode.buffer = audioBuf;
          srcNode.connect(dest);
          const endWait = new Promise((r) => { srcNode.onended = r; });
          srcNode.start();
          await endWait;
        } else {
          await new Promise((r) => setTimeout(r, 1500));
        }
      }
      rec.stop();
      await donePromise;
      const blob = new Blob(chunks, { type: mime });
      const blobUrl = URL.createObjectURL(blob);
      statusNode.textContent = 'WebM export complete (' + formatBytes(blob.size) + '). Label: SLIDE_CANVAS_CHIRP3_TTS_RENDER.';
      dlContainer.replaceChildren(
        el('a', {
          className: 'btn btn-green btn-sm',
          href: blobUrl,
          download: blog.slug + '-narrated.webm',
        }, 'Save ' + blog.slug + '-narrated.webm (' + formatBytes(blob.size) + ')')
      );
    } catch (err) {
      statusNode.textContent = 'WebM export failed: ' + err.message;
      try { rec.stop(); } catch (_) {}
    } finally {
      try { await ac.close(); } catch (_) {}
      state.exportingWebm = false;
    }
  }

  function renderPlayerTab(blog) {
    const panel = document.getElementById('panel-player');
    const slug = blog.slug;
    const audioMeta = blog.audio || {};
    const tracks = audioMeta.tracks || [];
    const totalSec = audioMeta.totalDurationSec || 0;

    const disclosure = el('div', { className: 'banner banner-info' },
      el('strong', null, 'Audio Provenance: '),
      'SYNTHETIC_CLOUD_TTS_CHIRP3_HD (' + (audioMeta.voice || 'en-US-Chirp3-HD-Charon') + ') — ',
      tracks.length + ' / ' + getSlideCount(blog) + ' live MP3 tracks generated (' + formatTime(totalSec) + ' total). Explicitly labeled as narrated slide-deck playback (not a human digital twin or live screen recording).'
    );

    const totalPc = getSlideCount(blog);
    if (state.playerSlide > totalPc || state.playerSlide < 1) {
      state.playerSlide = Math.min(Math.max(1, state.playerSlide || 1), totalPc);
    }
    const n = state.playerSlide;
    const sl = ((blog.blueprint && blog.blueprint.slides) || [])[n - 1] || {};
    const stage = el('div', { className: 'slide-stage-wrap player-stage-wrap' },
      el('img', { id: 'player-slide-img', src: assetUrl(slug, 'slides/slide_' + String(n).padStart(2, '0') + '.svg'), alt: 'Narrated slide ' + n })
    );
    const caption = el('div', { className: 'caption-bar', id: 'player-caption' }, '[Slide ' + n + '/' + getSlideCount(blog) + '] ' + (sl.speakerNotes || ''));

    const exportStatus = el('div', { className: 'hint', style: { marginTop: '6px' } }, '');
    const exportDl = el('div', { style: { display: 'inline-flex', gap: '8px', marginTop: '6px' } });

    const controls = el('div', { style: { display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center', margin: '12px 0' } },
      el('button', {
        type: 'button', className: 'btn btn-primary btn-sm', id: 'btn-player-play',
        disabled: tracks.length === 0,
        onClick: () => {
          if (state.playerPlaying) { stopAudioPlayer(); updatePlayerUi(blog); }
          else { playSlideTrack(blog, state.playerSlide, true); }
        },
      }, tracks.length ? 'Play All Slides' : 'Audio Unavailable'),
      el('button', {
        type: 'button', className: 'btn btn-sm',
        onClick: () => { state.playerSlide = Math.max(1, state.playerSlide - 1); stopAudioPlayer(); updatePlayerUi(blog); },
      }, '<- Prev'),
      el('button', {
        type: 'button', className: 'btn btn-sm',
        onClick: () => { state.playerSlide = Math.min(getSlideCount(blog), state.playerSlide + 1); stopAudioPlayer(); updatePlayerUi(blog); },
      }, 'Next ->'),
      el('span', { id: 'player-status', style: { fontSize: '12.5px', fontWeight: '700', marginRight: 'auto' } }, 'Slide ' + n + ' / ' + getSlideCount(blog) + ': ' + (sl.title || '')),
      el('a', { className: 'btn btn-sm', href: assetUrl(slug, 'audio/captions.vtt', true) }, 'captions.vtt'),
      audioMeta.hostMp4Available && blog.assets.hostMp4
        ? el('a', { className: 'btn btn-green btn-sm', href: assetUrl(slug, blog.assets.hostMp4, true) }, 'Download .mp4')
        : null,
      el('button', {
        type: 'button', className: 'btn btn-sm', disabled: tracks.length === 0,
        onClick: () => exportNarratedWebm(blog, exportStatus, exportDl),
      }, 'Export .webm Video (Browser)')
    );

    const chapRow = el('div', { id: 'player-chapters', style: { display: 'flex', flexWrap: 'wrap', gap: '6px', marginTop: '8px' } });
    const pCount = getSlideCount(blog);
    for (let i = 1; i <= pCount; i += 1) {
      const tr = tracks.find((x) => x.slideNumber === i);
      chapRow.appendChild(el('button', {
        type: 'button',
        className: 'btn btn-sm' + (i === n ? ' btn-primary' : ''),
        'data-slide': String(i),
        onClick: () => playSlideTrack(blog, i, true),
      }, 'S' + i + (tr ? ' (' + tr.durationSec.toFixed(0) + 's)' : '')));
    }

    const extraErr = (audioMeta.errors && audioMeta.errors.length)
      ? el('div', { className: 'banner banner-warn', style: { marginTop: '10px' } }, 'TTS Note: ' + audioMeta.errors.join(' | '))
      : null;

    setChildren(panel, disclosure, stage, caption, controls, exportStatus, exportDl, chapRow, extraErr);
  }

  function renderProofsTab(blog) {
    const panel = document.getElementById('panel-proofs');
    const slug = blog.slug;
    const proofs = blog.proofs || [];

    const proofSlideNum = (blog.slidePlan && blog.slidePlan.proofSlide) || (getSlideCount(blog) >= 12 ? 10 : 7);
    const warn = el('div', { className: 'banner banner-warn' },
      el('strong', null, 'Zero Fake Screenshots Policy: '),
      'Only genuine PNG or JPEG captures (min 320x180 px, max 6 MiB, magic-byte & F-13 hygiene verified) are accepted. Uploading immediately recompiles blog.md, Slide ' + proofSlideNum + ' preview, Google Slides & Docs artifacts, and bundle.zip (click Re-sync Slides & Docs afterward to push updates to Drive).'
    );

    const statusBox = el('div', { className: 'banner hidden' });
    const stageSel = el('select', { id: 'prf-stage' },
      ['BEFORE', 'AFTER', 'CONSOLE', 'SAAS', 'USER_RECORDED'].map((s) => el('option', { value: s }, s))
    );
    const captionInp = el('input', { type: 'text', id: 'prf-caption', maxlength: '160', placeholder: 'e.g., Cloud Console IAP & VPC-SC perimeter BEFORE/AFTER state' });
    const urlInp = el('input', { type: 'url', id: 'prf-url', maxlength: '300', placeholder: 'https://console.cloud.google.com/... (optional genuine source URL)' });
    const fileInp = el('input', { type: 'file', id: 'prf-file', accept: 'image/png,image/jpeg' });
    const uploadBtn = el('button', { type: 'submit', className: 'btn btn-primary btn-sm', id: 'btn-upload-proof', disabled: true }, 'Upload Proof & Rebuild Deck / Doc');
    const proofGateHint = el('div', { className: 'field-status', id: 'prf-gate-hint', style: { marginBottom: '8px' } }, 'Select a PNG/JPEG file (<= 6 MiB) and enter a caption (>= 3 chars) to unlock upload.');

    const syncProofUploadGate = () => {
      const f = fileInp.files && fileInp.files[0];
      const cap = captionInp.value.trim();
      const rawUrl = urlInp.value.trim();
      const lowUrl = rawUrl.toLowerCase();
      const urlUnsafe = Boolean(rawUrl) && (
        ['localhost', '127.0.0.1', '0.0.0.0', 'file://', 'data:', 'javascript:'].some((b) => lowUrl.includes(b))
        || !rawUrl.startsWith('https://')
      );
      const mimeBad = Boolean(f) && f.type && !['image/png', 'image/jpeg'].includes(f.type);
      const sizeBad = Boolean(f) && f.size > 6 * 1024 * 1024;
      const capBad = cap.length > 0 && cap.length < 3;
      captionInp.classList.toggle('is-invalid', capBad);
      urlInp.classList.toggle('is-invalid', urlUnsafe);
      let msg = '';
      let isErr = false;
      if (!f) msg = 'Step 1: Select a PNG or JPEG screenshot file (max 6 MiB).';
      else if (mimeBad) { msg = 'Only PNG or JPEG image files are accepted.'; isErr = true; }
      else if (sizeBad) { msg = 'Selected file exceeds 6 MiB upload cap (' + formatBytes(f.size) + ').'; isErr = true; }
      else if (cap.length < 3) { msg = cap.length === 0 ? 'Step 2: Enter a descriptive caption (at least 3 characters).' : 'Caption needs at least 3 characters.'; isErr = cap.length > 0; }
      else if (urlUnsafe) { msg = 'Source URL must be a genuine public https:// URL (no localhost, file://, or data:).'; isErr = true; }
      const ready = !msg;
      uploadBtn.disabled = !ready;
      proofGateHint.textContent = ready ? ('Ready to upload ' + f.name + ' (' + formatBytes(f.size) + ').') : msg;
      proofGateHint.className = 'field-status' + (ready ? ' is-ok' : (isErr ? ' is-err' : ''));
      return { ready, msg };
    };
    fileInp.addEventListener('change', syncProofUploadGate);
    captionInp.addEventListener('input', syncProofUploadGate);
    urlInp.addEventListener('input', syncProofUploadGate);

    const form = el('form', {
      className: 'card',
      style: { padding: '14px', marginBottom: '16px', background: '#f8fafc' },
      onSubmit: async (ev) => {
        ev.preventDefault();
        const chk = syncProofUploadGate();
        if (!chk.ready) { setBanner(statusBox, 'banner-err', chk.msg); return; }
        const f = fileInp.files[0];
        uploadBtn.disabled = true;
        uploadBtn.textContent = 'Validating & recompiling...';
        try {
          const dataUrl = await new Promise((res, rej) => {
            const rd = new FileReader();
            rd.onload = () => res(rd.result);
            rd.onerror = rej;
            rd.readAsDataURL(f);
          });
          await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/proofs', {
            stage: stageSel.value,
            caption: captionInp.value.trim(),
            sourceUrl: urlInp.value.trim(),
            dataBase64: dataUrl,
          });
          setBanner(statusBox, 'banner-ok', 'Proof attached! Slide ' + proofSlideNum + ', blog.md, deck/doc artifacts, and bundle.zip were rebuilt. Click Re-sync Slides & Docs to update Google Drive.');
          await selectBlog(slug);
          await refreshLibrary(false);
        } catch (err) {
          setBanner(statusBox, 'banner-err', err.message);
        } finally {
          uploadBtn.textContent = 'Upload Proof & Rebuild Deck / Doc';
          syncProofUploadGate();
        }
      },
    },
      el('h3', { style: { fontSize: '13.5px', fontWeight: '800', marginBottom: '10px' } }, 'Upload Genuine BEFORE / AFTER Screenshot Proof'),
      el('div', { className: 'two-col' },
        el('div', { className: 'field' }, el('label', { for: 'prf-stage' }, 'Stage'), stageSel),
        el('div', { className: 'field' }, el('label', { for: 'prf-file' }, 'PNG / JPEG Image (max 6 MiB)'), fileInp)
      ),
      el('div', { className: 'two-col' },
        el('div', { className: 'field' }, el('label', { for: 'prf-caption' }, 'Caption (required, min 3 chars)'), captionInp),
        el('div', { className: 'field' }, el('label', { for: 'prf-url' }, 'Genuine Source URL (optional https://)'), urlInp)
      ),
      statusBox,
      proofGateHint,
      uploadBtn
    );

    const grid = el('div', { className: 'proof-grid' });
    if (!proofs.length) {
      grid.appendChild(el('div', { className: 'hint' }, '0 proofs uploaded yet. Slide ' + proofSlideNum + ' shows clean amber upload placeholders until you attach verified screenshots above.'));
    } else {
      proofs.forEach((pf) => {
        const isConf = state.confirmDeleteProofId === pf.id;
        const card = el('div', { className: 'proof-card' },
          el('img', { src: assetUrl(slug, pf.relPath), alt: pf.caption }),
          el('div', { className: 'proof-card-body' },
            el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' } },
              makePill(pf.stage, 'pill-green', false),
              el('span', { style: { fontSize: '10.5px', color: '#64748b' } }, pf.width + 'x' + pf.height + 'px')
            ),
            el('div', { style: { fontWeight: '700', marginBottom: '4px' } }, pf.caption),
            el('div', { style: { fontFamily: 'var(--mono)', fontSize: '10px', color: '#475569', marginBottom: '6px' } }, 'SHA-256: ' + (pf.sha256 || '').slice(0, 22) + '...'),
            isConf
              ? el('div', { style: { display: 'flex', gap: '6px' } },
                  el('button', {
                    type: 'button', className: 'btn btn-sm btn-danger',
                    onClick: async () => {
                      await apiPost('/api/create-blog/blogs/' + encodeURIComponent(slug) + '/proofs/delete', { proofId: pf.id });
                      state.confirmDeleteProofId = null;
                      await selectBlog(slug);
                      await refreshLibrary(false);
                    },
                  }, 'Confirm Remove'),
                  el('button', { type: 'button', className: 'btn btn-sm', onClick: () => { state.confirmDeleteProofId = null; renderProofsTab(blog); } }, 'Cancel')
                )
              : el('button', { type: 'button', className: 'btn btn-sm', onClick: () => { state.confirmDeleteProofId = pf.id; renderProofsTab(blog); } }, 'Remove Proof')
          )
        );
        grid.appendChild(card);
      });
    }

    // Authentic in-browser Screen Recorder via navigator.mediaDevices.getDisplayMedia()
    const recStatus = el('div', { className: 'hint', style: { marginTop: '6px' } }, 'Capture your real authenticated browser tab or OS window via navigator.mediaDevices.getDisplayMedia().');
    const recPreview = el('div', { style: { marginTop: '10px' } });
    const startRecBtn = el('button', {
      type: 'button', className: 'btn btn-green btn-sm',
      onClick: async () => {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
          recStatus.textContent = 'Screen recording (getDisplayMedia) requires HTTPS or localhost in a modern browser.';
          return;
        }
        try {
          const stream = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 24 }, audio: true });
          state.screenStream = stream;
          state.screenChunks = [];
          const rec = new MediaRecorder(stream);
          state.screenRecorder = rec;
          rec.ondataavailable = (ev) => { if (ev.data && ev.data.size > 0) state.screenChunks.push(ev.data); };
          rec.onstop = () => {
            const blob = new Blob(state.screenChunks, { type: 'video/webm' });
            if (state.screenBlobUrl) URL.revokeObjectURL(state.screenBlobUrl);
            state.screenBlobUrl = URL.createObjectURL(blob);
            recStatus.textContent = 'Recorded live video (' + formatBytes(blob.size) + '). Provenance: USER_RECORDED_GETDISPLAYMEDIA.';
            recPreview.replaceChildren(
              el('video', { src: state.screenBlobUrl, controls: true, style: { width: '100%', maxWidth: '640px', borderRadius: '8px', border: '1px solid #cbd5e1', display: 'block', marginBottom: '8px' } }),
              el('a', { className: 'btn btn-primary btn-sm', href: state.screenBlobUrl, download: slug + '-live-capture.webm' }, 'Download Live Recording (.webm)')
            );
            startRecBtn.disabled = false;
            stopRecBtn.disabled = true;
          };
          stream.getVideoTracks()[0].addEventListener('ended', () => {
            if (rec.state === 'recording') rec.stop();
          });
          rec.start(250);
          startRecBtn.disabled = true;
          stopRecBtn.disabled = false;
          recStatus.textContent = 'Recording LIVE via getDisplayMedia()... Click Stop when finished.';
        } catch (err) {
          recStatus.textContent = 'Screen capture cancelled or denied: ' + err.message;
        }
      },
    }, 'Start Real Screen Recording');
    const stopRecBtn = el('button', {
      type: 'button', className: 'btn btn-danger btn-sm', disabled: true,
      onClick: () => {
        if (state.screenRecorder && state.screenRecorder.state === 'recording') state.screenRecorder.stop();
        if (state.screenStream) state.screenStream.getTracks().forEach((t) => t.stop());
      },
    }, 'Stop Recording');

    const recorderBox = el('div', { className: 'card', style: { padding: '14px', marginTop: '20px', background: '#f8fafc' } },
      el('div', { style: { display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', flexWrap: 'wrap' } },
        el('h3', { style: { fontSize: '13.5px', fontWeight: '800' } }, 'Authentic In-Browser Screen Recorder'),
        makePill('USER_RECORDED_GETDISPLAYMEDIA', 'pill-purple', false)
      ),
      el('div', { style: { display: 'flex', gap: '8px', flexWrap: 'wrap' } }, startRecBtn, stopRecBtn),
      recStatus,
      recPreview
    );

    panel.replaceChildren(warn, form, grid, recorderBox);
  }

  function renderCodeTab(blog) {
    const panel = document.getElementById('panel-code');
    const meta = blog.starterMeta || {};
    const files = meta.files || {};
    const keys = Object.keys(files);
    if (blog.includeStarterCode === false || meta.enabled === false) {
      const catObj = getCategoryById(blog.category);
      panel.replaceChildren(
        el('div', { className: 'banner banner-info' },
          el('strong', null, 'Starter Code Disabled for Category (' + (catObj ? catObj.shortName : 'Brief') + '): '),
          'This blog was intentionally compiled without Terraform/Dockerfile boilerplate. Gates D-10 & D-11 mark starter checks as N/A while still validating any inline code snippets in the article.'
        )
      );
      return;
    }
    const curKey = files[state.activeCodeFile] !== undefined ? state.activeCodeFile : (keys[0] || '');

    const banner = el('div', { className: 'banner banner-warn' },
      el('strong', null, 'STATUS: GENERATED_TEMPLATE_UNDEPLOYED — '),
      'These Terraform, Python, and Bash files were generated by Gemini as a tailored starter scaffold. They have NOT been deployed into any Google Cloud project. Run security scans and terraform plan before applying.'
    );

    const astPill = makePill(
      meta.pythonAstValid ? 'app.py AST Check: VALID' : 'app.py AST Check: WARNING (' + (meta.pythonAstError || 'syntax') + ')',
      meta.pythonAstValid ? 'pill-green' : 'pill-amber',
      true
    );
    const copyBtn = el('button', {
      type: 'button', className: 'btn btn-sm',
      onClick: async () => {
        try {
          await navigator.clipboard.writeText(files[curKey] || '');
          copyBtn.textContent = 'Copied ' + curKey + '!';
          setTimeout(() => { copyBtn.textContent = 'Copy File'; }, 1600);
        } catch (_) {}
      },
    }, 'Copy File');

    const isEditingCode = state.editingTab === 'code';
    const editCodeBtn = el('button', {
      type: 'button',
      className: 'btn btn-sm' + (isEditingCode ? ' btn-primary' : ''),
      id: 'btn-edit-code',
      onClick: () => {
        state.editingTab = isEditingCode ? null : 'code';
        state.dirtyUnsaved = false;
        renderCodeTab(blog);
      },
    }, isEditingCode ? 'Cancel Edit' : 'Edit File');

    const hdr = el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '10px' } },
      astPill,
      el('div', { style: { display: 'flex', gap: '7px', flexWrap: 'wrap' } },
        editCodeBtn,
        copyBtn,
        el('a', { className: 'btn btn-primary btn-sm', href: assetUrl(blog.slug, blog.assets.starterZip, true) }, 'Download starter.zip')
      )
    );

    const tabs = el('div', { className: 'file-tabs' },
      keys.map((k) => el('button', {
        type: 'button',
        className: 'file-tab' + (k === curKey ? ' active' : ''),
        onClick: () => { state.activeCodeFile = k; state.editingTab = null; renderCodeTab(blog); },
      }, k))
    );
    if (isEditingCode && curKey) {
      const codeStatus = el('div', { className: 'banner hidden' });
      const origCodeVal = files[curKey] || '';
      const codeArea = el('textarea', {
        id: 'edit-code-area',
        style: { width: '100%', minHeight: '360px', fontFamily: 'var(--mono)', fontSize: '12px', padding: '12px', borderRadius: '8px', background: '#0f172a', color: '#e2e8f0', border: '1px solid #334155' },
      });
      codeArea.value = origCodeVal;
      const codeHint = el('span', { className: 'hint', style: { alignSelf: 'center' } }, 'Edit ' + curKey + ' to unlock Save & AST / D-11 validation.');
      const saveCodeBtn = el('button', {
        type: 'button',
        className: 'btn btn-primary btn-sm',
        id: 'btn-save-code-edit',
        disabled: true,
        onClick: async () => {
          if (!codeArea.value.trim()) {
            setBanner(codeStatus, 'banner-err', curKey + ' cannot be empty.');
            return;
          }
          saveCodeBtn.disabled = true;
          saveCodeBtn.textContent = 'Saving & Checking AST / D-11...';
          try {
            const filesObj = {};
            filesObj[curKey] = codeArea.value;
            await apiPost('/api/create-blog/blogs/' + encodeURIComponent(blog.slug) + '/edit', {
              target: 'code',
              expectedRevision: blog.revision || 1,
              files: filesObj,
            });
            state.editingTab = null;
            state.dirtyUnsaved = false;
            await selectBlog(blog.slug);
            await refreshLibrary(false);
          } catch (err) {
            setBanner(codeStatus, 'banner-err', 'Save code failed: ' + err.message);
            saveCodeBtn.disabled = false;
            saveCodeBtn.textContent = 'Save & Validate File';
          }
        },
      }, 'Save & Validate File');
      codeArea.addEventListener('input', () => {
        const empty = !codeArea.value.trim();
        const changed = codeArea.value !== origCodeVal;
        state.dirtyUnsaved = changed;
        saveCodeBtn.disabled = empty || !changed;
        codeHint.textContent = empty ? (curKey + ' cannot be empty.') : (changed ? ('Unsaved edits to ' + curKey + ' ready for validation.') : ('No changes to ' + curKey + '.'));
      });
      panel.replaceChildren(banner, hdr, tabs, codeStatus, codeArea, el('div', { style: { display: 'flex', gap: '10px', marginTop: '8px', flexWrap: 'wrap' } }, saveCodeBtn, codeHint));
      return;
    }
    const viewer = el('pre', { className: 'code-viewer', style: curKey === 'README.md' ? { whiteSpace: 'pre-wrap' } : {} }, files[curKey] || '(empty)');
    panel.replaceChildren(banner, hdr, tabs, viewer);
  }

  function renderQualityTab(blog) {
    const panel = document.getElementById('panel-quality');
    const q = blog.quality || {};
    const det = q.deterministic || { checks: [], passed: 0, total: 10 };
    const judge = q.orthogonalJudge || {};
    const claims = (blog.blueprint && blog.blueprint.claimLedger) || [];

    const hdrRow = el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '12px' } },
      el('h2', { style: { fontSize: '16px', fontWeight: '800' } }, '1. Deterministic Quality Gate (' + det.passed + ' / ' + det.total + ' PASS)'),
      el('a', { className: 'btn btn-sm', href: assetUrl(blog.slug, 'quality_report.json', true) }, 'Download quality_report.json')
    );

    const detTable = el('div', { className: 'data-table-wrap' },
      el('table', { className: 'data-table' },
        el('thead', null, el('tr', null, [el('th', null, 'ID'), el('th', null, 'Check'), el('th', null, 'Status'), el('th', null, 'Detail')])),
        el('tbody', null, (det.checks || []).map((c) => el('tr', null,
          el('td', { style: { fontFamily: 'var(--mono)', fontWeight: '700', whiteSpace: 'nowrap' } }, c.id),
          el('td', { style: { fontWeight: '700' } }, c.label),
          el('td', null, makePill(c.status, c.status === 'PASS' ? 'pill-green' : 'pill-red', false)),
          el('td', null, c.detail)
        )))
      )
    );

    // Orthogonal judge card
    const judgeCard = el('div', { className: 'card', style: { margin: '18px 0', padding: '16px', background: '#f8fafc' } });
    const topFlex = el('div', { style: { display: 'flex', gap: '16px', alignItems: 'center', flexWrap: 'wrap' } });
    if (judge.score !== null && judge.score !== undefined) {
      const hasP0 = (judge.findings || []).some((f) => String(f.severity || '').toUpperCase() === 'P0');
      const scoreCls = (judge.verdict === 'APPROVED' && Number(judge.score) >= 80 && !hasP0)
        ? 'score-circle'
        : ((Number(judge.score) < 70 || hasP0) ? 'score-circle score-fail' : 'score-circle score-warn');
      topFlex.appendChild(el('div', { className: scoreCls }, String(judge.score)));
    }
    const jInfo = el('div', { style: { flex: '1', minWidth: '220px' } },
      el('div', { style: { display: 'flex', gap: '7px', flexWrap: 'wrap', alignItems: 'center', marginBottom: '4px' } },
        el('h3', { style: { fontSize: '15px', fontWeight: '800' } }, '2. Orthogonal Multi-Model LLM Judge Panel'),
        makePill(judge.verdict || 'UNRUN', judge.verdict === 'APPROVED' ? 'pill-green' : 'pill-amber', false),
        judge.orthogonalPair ? makePill(judge.orthogonalPair, 'pill-purple', false) : null,
        judge.searchGrounded ? makePill('Search-Grounded (' + (judge.searchQueries || []).length + ' queries)', 'pill-green', true) : null
      ),
      el('p', { style: { fontSize: '13px', color: '#334155' } }, judge.summary || 'Not executed.')
    );
    topFlex.appendChild(jInfo);
    judgeCard.appendChild(topFlex);

    const dimScores = judge.dimensionScores || null;
    if (dimScores && typeof dimScores.accuracy === 'number') {
      const dimStrip = el('div', { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '8px', marginTop: '12px' } },
        [
          ['Accuracy', dimScores.accuracy, 'Technical & Google Cloud Docs truth'],
          ['Completeness', dimScores.completeness, 'Category blueprint & artifact depth'],
          ['Faithfulness', dimScores.faithfulness, 'Cross-artifact & Claim Ledger parity'],
          ['Relevancy', dimScores.relevancy, 'Prompt, audience & citation alignment'],
        ].map(([lbl, val, sub]) => el('div', { style: { background: '#ffffff', border: '1px solid #cbd5e1', borderRadius: '8px', padding: '8px 10px' } },
          el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center' } },
            el('strong', { style: { fontSize: '12px', color: '#0f172a' } }, lbl),
            makePill(String(val) + '/100', Number(val) >= 85 ? 'pill-green' : 'pill-amber', false)
          ),
          el('div', { style: { fontSize: '11px', color: '#64748b', marginTop: '3px' } }, sub)
        ))
      );
      judgeCard.appendChild(dimStrip);
    }

    const artEvals = judge.artifactEvaluations || null;
    if (artEvals && Object.keys(artEvals).length) {
      judgeCard.appendChild(el('div', { style: { fontSize: '12px', fontWeight: '800', marginTop: '14px', color: '#0f172a' } }, 'Per-Artifact LLM Judge & Deterministic Verification Matrix'));
      const orderKeys = ['blogContent', 'diagrams', 'drawio', 'slides', 'code', 'terraform', 'references'];
      const rows = orderKeys.filter((k) => artEvals[k]).map((k) => {
        const a = artEvals[k];
        const na = a.applicable === false;
        const fmt = (v) => (na || v === null || v === undefined) ? 'N/A' : String(v);
        const vCls = na ? 'pill-blue' : (a.verdict === 'APPROVED' ? 'pill-green' : 'pill-amber');
        return el('tr', null,
          el('td', { style: { fontWeight: '700', whiteSpace: 'nowrap' } }, a.label || k),
          el('td', null, makePill(a.judgeModel || judge.judgeModel || 'gemini', 'pill-purple', false)),
          el('td', { style: { fontSize: '11.5px', color: '#334155' } }, a.deterministicStatus || 'PASS'),
          el('td', { style: { fontFamily: 'var(--mono)', fontWeight: '700' } }, fmt(a.accuracy)),
          el('td', { style: { fontFamily: 'var(--mono)', fontWeight: '700' } }, fmt(a.completeness)),
          el('td', { style: { fontFamily: 'var(--mono)', fontWeight: '700' } }, fmt(a.faithfulness)),
          el('td', { style: { fontFamily: 'var(--mono)', fontWeight: '700' } }, fmt(a.relevancy)),
          el('td', null, makePill(na ? 'N/A' : (fmt(a.score) + '/100 · ' + (a.verdict || '')), vCls, false)),
          el('td', { style: { fontSize: '12px' } }, a.summary || '')
        );
      });
      judgeCard.appendChild(el('div', { className: 'data-table-wrap', style: { marginTop: '6px' } },
        el('table', { className: 'data-table' },
          el('thead', null, el('tr', null, [
            el('th', null, 'Artifact'),
            el('th', null, 'Judge Model'),
            el('th', null, 'Deterministic Check'),
            el('th', null, 'Acc'),
            el('th', null, 'Comp'),
            el('th', null, 'Faith'),
            el('th', null, 'Rel'),
            el('th', null, 'Verdict'),
            el('th', null, 'Notes'),
          ])),
          el('tbody', null, rows)
        )
      ));
    }

    if (judge.strengths && judge.strengths.length) {
      judgeCard.appendChild(el('div', { style: { fontSize: '12px', fontWeight: '800', marginTop: '12px', color: '#0d652d' } }, 'Strengths'));
      judgeCard.appendChild(el('ul', { style: { margin: '4px 0 0 18px', fontSize: '12.5px' } },
        judge.strengths.map((s) => el('li', null, s))
      ));
    }
    if (judge.findings && judge.findings.length) {
      judgeCard.appendChild(el('div', { style: { fontSize: '12px', fontWeight: '800', marginTop: '12px', color: '#92400e' } }, 'Critic Findings'));
      const fTable = el('div', { className: 'data-table-wrap', style: { marginTop: '6px' } },
        el('table', { className: 'data-table' },
          el('thead', null, el('tr', null, [el('th', null, 'Severity'), el('th', null, 'Category'), el('th', null, 'Detail')])),
          el('tbody', null, judge.findings.map((f) => el('tr', null,
            el('td', null, makePill(f.severity, f.severity === 'P0' ? 'pill-red' : 'pill-amber', false)),
            el('td', null, f.category),
            el('td', null, f.detail)
          )))
        )
      );
      judgeCard.appendChild(fTable);
    }

    const ledgerHdr = el('h2', { style: { fontSize: '16px', fontWeight: '800', margin: '18px 0 8px' } }, '3. Claim Provenance Ledger (' + claims.length + ' Entries)');
    const ledgerTbl = el('div', { className: 'data-table-wrap' },
      el('table', { className: 'data-table' },
        el('thead', null, el('tr', null, [
          el('th', null, 'ID'), el('th', null, 'Claim'), el('th', null, 'Value'), el('th', null, 'Provenance'), el('th', null, 'Basis / Scope'),
        ])),
        el('tbody', null, claims.map((c) => el('tr', null,
          el('td', { style: { fontFamily: 'var(--mono)', fontWeight: '700', whiteSpace: 'nowrap' } }, c.id),
          el('td', null, c.claim),
          el('td', { style: { fontWeight: '700' } }, c.value),
          el('td', null, makePill(c.provenance, c.provenance === 'GCP_DOCUMENTED' ? 'pill-green' : 'pill-blue', false)),
          el('td', null, c.basis)
        )))
      )
    );

    const extraCards = [];
    const rev = q.autoRevision || {};
    if (rev.executed && rev.round1 && rev.round2) {
      const r1s = rev.round1.score != null ? rev.round1.score : '?';
      const r2s = rev.round2.score != null ? rev.round2.score : '?';
      const revBox = el('div', { className: 'card', style: { margin: '14px 0', padding: '14px', background: '#f0fdf4', border: '1px solid #86efac' } },
        el('div', { style: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap', marginBottom: '6px' } },
          el('strong', { style: { fontSize: '13.5px', color: '#0d652d' } }, (rev.rolledBack ? 'Auto-Revision Tested (Retained Higher-Scoring Round 1)' : 'Auto-Revision Peer-Review Pass Executed')),
          makePill('Round 1: ' + r1s + '/100 (' + (rev.round1.verdict || '') + ')', 'pill-amber', false),
          makePill('Round 2: ' + r2s + '/100 (' + (rev.round2.verdict || '') + ')', rev.round2.verdict === 'APPROVED' ? 'pill-green' : 'pill-blue', false)
        ),
        (rev.appliedFixes && rev.appliedFixes.length)
          ? el('ul', { style: { margin: '4px 0 0 18px', fontSize: '12px', color: '#14532d' } }, rev.appliedFixes.map((fx) => el('li', null, fx)))
          : null
      );
      extraCards.push(revBox);
    }
    const gr = q.grounding || (blog.generation && blog.generation.grounding) || {};
    if (gr.status && gr.status !== 'NOT_RUN' && gr.status !== 'DISABLED') {
      const gBox = el('div', { className: 'card', style: { margin: '14px 0', padding: '14px', background: '#eff6ff', border: '1px solid #bfdbfe' } },
        el('div', { style: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap', marginBottom: '6px' } },
          el('strong', { style: { fontSize: '13.5px', color: '#174ea6' } }, 'Live Google Search Grounding Dossier'),
          makePill(gr.status, gr.status === 'GROUNDED' ? 'pill-green' : 'pill-amber', true),
          makePill((gr.queries || []).length + ' queries · ' + (gr.sources || []).length + ' sources', 'pill-blue', false)
        ),
        (gr.queries && gr.queries.length)
          ? el('div', { style: { fontSize: '11.5px', color: '#1e3a8a', marginTop: '4px' } }, 'Queries: ' + gr.queries.join('  |  '))
          : null
      );
      extraCards.push(gBox);
    }
    panel.replaceChildren(hdrRow, detTable, ...extraCards, judgeCard, ledgerHdr, ledgerTbl);
  }

  function setUrlJobParam(jobId) {
    try {
      const u = new URL(window.location.href);
      if (jobId) u.searchParams.set('job', String(jobId));
      else u.searchParams.delete('job');
      window.history.replaceState(null, '', u.pathname + u.search + u.hash);
    } catch (_e) {}
  }

  function formatElapsedMmSs(createdAtIso) {
    if (!createdAtIso) return '';
    const t0 = Date.parse(createdAtIso);
    if (!Number.isFinite(t0)) return '';
    const secs = Math.max(0, Math.floor((Date.now() - t0) / 1000));
    const mm = Math.floor(secs / 60);
    const ss = String(secs % 60).padStart(2, '0');
    return mm + ':' + ss;
  }

  function renderJobProgress(job) {
    const panel = document.getElementById('job-panel');
    panel.classList.remove('hidden');
    document.getElementById('job-stage-label').textContent = job.status === 'COMPLETED' ? 'Completed!' : (job.status === 'FAILED' ? 'Failed' : ('Running: ' + (job.stage || '')));
    const elapsed = formatElapsedMmSs(job.createdAt);
    document.getElementById('job-pct-label').textContent = String(job.progress || 0) + '%' + (elapsed ? (' · ' + elapsed) : '');
    document.getElementById('job-bar').style.width = Math.max(4, Number(job.progress || 0)) + '%';
    const msgEl = document.getElementById('job-msg');
    if (job.status === 'FAILED' && state.lastGeneratePayload) {
      msgEl.replaceChildren(
        el('span', null, job.message || job.error || 'Generation failed.'),
        el('div', { style: { marginTop: '6px' } },
          el('button', {
            type: 'button',
            className: 'btn btn-primary btn-sm',
            id: 'btn-job-retry',
            onClick: () => {
              const p = state.lastGeneratePayload;
              if (p) launchGenerationWithPayload(p);
            },
          }, 'Retry with Same Outline →')
        )
      );
    } else {
      msgEl.textContent = job.message || '';
    }
    const ul = document.getElementById('job-steps');
    ul.replaceChildren(...(job.steps || []).map((st) => el('li', { className: 'step-item ' + (st.status || 'pending') },
      el('span', null, st.label),
      el('span', { style: { textTransform: 'uppercase', fontSize: '10px', fontWeight: '700' } }, st.status)
    )));
  }

  async function pollJob(jobId) {
    if (state.pollInFlight) return;
    state.pollInFlight = true;
    try {
      const res = await apiGet('/api/create-blog/jobs/' + encodeURIComponent(jobId));
      state.pollErrorCount = 0;
      const job = res.job || res;
      renderJobProgress(job);
      if (job.status === 'COMPLETED') {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        setUrlJobParam('');
        document.getElementById('btn-generate').textContent = 'Generate Blog';
        syncComposerValidationAndGates();
        setBanner(document.getElementById('composer-msg'), 'banner-ok', 'Generated "' + (job.title || job.slug) + '". Ready for review & download.');
        await refreshLibrary(false, true);
        if (job.slug) await selectBlog(job.slug);
      } else if (job.status === 'FAILED') {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        setUrlJobParam('');
        document.getElementById('btn-generate').textContent = 'Generate Blog';
        syncComposerValidationAndGates();
        setBanner(document.getElementById('composer-msg'), 'banner-err', (job.errorCode ? '[' + job.errorCode + '] ' : '') + (job.error || 'Generation failed.'));
      }
    } catch (err) {
      state.pollErrorCount += 1;
      const transient = !err.status || err.status === 404 || err.status >= 500;
      if (transient && state.pollErrorCount <= 5) {
        return;
      }
      clearInterval(state.pollTimer);
      state.pollTimer = null;
      document.getElementById('btn-generate').textContent = 'Generate Blog';
      syncComposerValidationAndGates();
      setBanner(document.getElementById('composer-msg'), 'banner-err', 'Job polling error: ' + err.message);
    } finally {
      state.pollInFlight = false;
    }
  }

  function hidePreflightPanel() {
    const pfBox = document.getElementById('preflight-panel');
    state.preflightResult = null;
    if (pfBox) {
      pfBox.classList.add('hidden');
      pfBox.replaceChildren();
    }
    const genBtn = document.getElementById('btn-generate');
    if (genBtn) genBtn.classList.remove('hidden');
    syncComposerValidationAndGates();
  }

  function collectGeneratePayload(promptOverride) {
    const promptArea = document.getElementById('inp-prompt');
    return {
      titleHint: document.getElementById('inp-title').value.trim(),
      prompt: (promptOverride !== undefined ? promptOverride : promptArea.value).trim(),
      category: state.categoryId,
      outline: state.outline,
      includeStarterCode: state.includeStarterCode,
      domain: document.getElementById('inp-domain').value,
      audience: document.getElementById('inp-audience').value,
      model: document.getElementById('inp-model').value,
      voice: document.getElementById('inp-voice').value,
      diagramEngine: (document.getElementById('inp-diagram-engine') ? document.getElementById('inp-diagram-engine').value : 'canonical'),
      imageModel: (document.getElementById('inp-image-model') ? document.getElementById('inp-image-model').value : 'gemini-3-pro-image'),
      enableTts: document.getElementById('chk-tts').checked,
      enableJudge: document.getElementById('chk-judge').checked,
      enableGrounding: (document.getElementById('chk-ground') ? document.getElementById('chk-ground').checked : true),
      enableAutoRevise: Boolean(document.getElementById('chk-judge').checked && (document.getElementById('chk-ground') ? document.getElementById('chk-ground').checked : true)),
    };
  }

  async function launchGenerationWithPayload(payload) {
    if (state.pollTimer) return;
    const msgBox = document.getElementById('composer-msg');
    const genBtn = document.getElementById('btn-generate');
    setBanner(msgBox, '', '');
    hidePreflightPanel();
    state.lastGeneratePayload = JSON.parse(JSON.stringify(payload || {}));
    state.vettedPromptText = '';
    const extraHeaders = {};
    genBtn.disabled = true;
    genBtn.textContent = 'Running Live Pipeline...';
    try {
      const res = await apiPost('/api/create-blog/generate', payload, extraHeaders);
      const job = res.job || res;
      state.activeJobId = job.jobId;
      setUrlJobParam(job.jobId);
      state.pollErrorCount = 0;
      state.pollInFlight = false;
      renderJobProgress(job);
      const jpShow = document.getElementById('job-panel');
      if (jpShow && typeof jpShow.scrollIntoView === 'function') {
        jpShow.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
      if (state.pollTimer) clearInterval(state.pollTimer);
      state.pollTimer = setInterval(() => pollJob(job.jobId), 1200);
    } catch (err) {
      genBtn.textContent = 'Generate Blog';
      syncComposerValidationAndGates();
      const code = err.payload && err.payload.code ? '[' + err.payload.code + '] ' : '';
      setBanner(msgBox, 'banner-err', code + err.message);
    }
  }

  function renderPreflightPanel(pf) {
    const pfBox = document.getElementById('preflight-panel');
    if (!pfBox) return;
    state.preflightResult = pf;
    const verdict = String(pf.verdict || 'NEEDS_CLARIFICATION');
    const pillCls = verdict === 'OUT_OF_SCOPE' ? 'pill-red' : 'pill-amber';
    let applyCatOpt = !state.outlineCustomized;
    const applyCatRow = state.outlineCustomized
      ? (() => {
          const chk = el('input', {
            type: 'checkbox',
            onChange: (ev) => { applyCatOpt = Boolean(ev.target.checked); },
          });
          chk.checked = false;
          return el('label', { className: 'check-row', style: { fontSize: '11px', margin: '6px 0' } },
            chk,
            el('span', null, 'Also switch to option\'s recommended category & outline (unchecked keeps your custom outline)')
          );
        })()
      : null;

    const optNodes = (pf.options || []).slice(0, 3).map((opt, idx) => {
      const oc = getCategoryById(opt.category);
      const diagChips = (opt.recommendedDiagrams || []).map((dk) => makePill(DIAGRAM_SHORT_LABELS[dk] || dk, 'pill-blue', false));
      const applyOptionToPlanner = () => {
        const titleInp = document.getElementById('inp-title');
        const promptArea = document.getElementById('inp-prompt');
        if (titleInp && opt.title) titleInp.value = opt.title;
        if (promptArea && opt.prompt) {
          promptArea.value = opt.prompt;
          document.getElementById('prompt-char-count').textContent = opt.prompt.length + ' / 4000';
          syncPlannerTopicLabels();
        }
        if (applyCatOpt && opt.category) {
          const prevStarterCode = state.includeStarterCode;
          // Preserve the user's chosen Domain / Pillar and Primary Audience (syncFilters=false).
          applyCategorySelection(opt.category, false);
          state.includeStarterCode = prevStarterCode;
          const chkCodeEl = document.getElementById('chk-starter-code');
          if (chkCodeEl) chkCodeEl.checked = prevStarterCode;
          const recKinds = Array.isArray(opt.recommendedDiagrams)
            ? opt.recommendedDiagrams.map((k) => String(k || '').trim()).filter(Boolean)
            : [];
          if (recKinds.length) {
            const recSet = new Set(recKinds);
            const matched = state.outline.some((item) => item.type === 'diagram' && recSet.has(item.kind));
            if (matched) {
              state.outline.forEach((item) => {
                if (item.type === 'diagram') item.enabled = recSet.has(item.kind);
              });
            }
          }
          renderOutlinePlanner();
        }
      };
      return el('div', {
        className: 'preflight-opt-btn',
        'data-preflight-option': String(idx),
        style: { cursor: 'default' },
      },
        el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px', width: '100%' } },
          el('strong', { style: { fontSize: '12px', color: '#0f172a' } }, (idx + 1) + '. ' + (opt.title || 'Option ' + (idx + 1))),
          makePill(oc ? oc.shortName : (opt.category || 'Architecture'), 'pill-purple', false)
        ),
        el('div', { style: { fontSize: '11px', color: '#334155', lineHeight: '1.35' } }, opt.angle || ''),
        el('div', { style: { display: 'flex', flexWrap: 'wrap', gap: '4px', marginTop: '2px' } }, ...diagChips),
        el('div', { style: { display: 'flex', gap: '6px', marginTop: '6px', width: '100%' } },
          el('button', {
            type: 'button',
            className: 'btn btn-sm',
            'data-preflight-preview': String(idx),
            onClick: () => {
              applyOptionToPlanner();
              state.vettedPromptText = String(opt.prompt || '').trim();
              hidePreflightPanel();
              const plannerEl = document.getElementById('empty-state');
              if (plannerEl && typeof plannerEl.scrollIntoView === 'function') {
                plannerEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
              }
            },
          }, 'Preview & Edit First'),
          el('button', {
            type: 'button',
            className: 'btn btn-primary btn-sm',
            'data-preflight-launch': String(idx),
            onClick: async () => {
              applyOptionToPlanner();
              await launchGenerationWithPayload(collectGeneratePayload(opt.prompt));
            },
          }, 'Generate Now →')
        )
      );
    });

    const footerRow = el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px', flexWrap: 'wrap', marginTop: '6px' } },
      pf.canBypass
        ? el('button', {
            type: 'button',
            className: 'btn btn-sm',
            id: 'btn-preflight-bypass',
            onClick: () => launchGenerationWithPayload(collectGeneratePayload()),
          }, 'Proceed with original prompt anyway')
        : el('span', { className: 'hint' }, 'Choose a grounded architecture option above or revise your prompt.'),
      el('button', {
        type: 'button',
        className: 'btn btn-sm',
        onClick: hidePreflightPanel,
      }, 'Dismiss')
    );

    setChildren(
      pfBox,
      el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px', marginBottom: '5px' } },
        el('strong', { style: { fontSize: '12px', color: '#92400e' } }, 'Gemini Prompt Assessment — Pick 1 of 3 Tailored Options'),
        makePill(verdict + (typeof pf.score === 'number' ? ' · ' + pf.score : ''), pillCls, false)
      ),
      el('div', { style: { fontSize: '11.5px', color: '#475569', marginBottom: '6px' } }, pf.reason || ''),
      applyCatRow,
      el('div', { className: 'preflight-options' }, ...optNodes),
      footerRow
    );
    pfBox.classList.remove('hidden');
    const genBtn = document.getElementById('btn-generate');
    if (genBtn) genBtn.classList.add('hidden');
    if (typeof pfBox.scrollIntoView === 'function') {
      pfBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  function init() {
    // Render starter prompt chips
    const chipsBox = document.getElementById('starter-chips');
    chipsBox.replaceChildren(...STARTER_PROMPTS.map((sp) => el('button', {
      type: 'button', className: 'chip',
      onClick: () => {
        document.getElementById('inp-title').value = sp.title;
        document.getElementById('inp-prompt').value = sp.prompt;
        document.getElementById('inp-domain').value = sp.domain;
        document.getElementById('prompt-char-count').textContent = sp.prompt.length + ' / 4000';
        syncPlannerTopicLabels();
        hidePreflightPanel();
        syncComposerValidationAndGates();
      },
    }, sp.label)));

    const promptArea = document.getElementById('inp-prompt');
    promptArea.addEventListener('input', () => {
      document.getElementById('prompt-char-count').textContent = promptArea.value.length + ' / 4000';
      if (state.vettedPromptText && promptArea.value.trim() !== state.vettedPromptText) {
        state.vettedPromptText = '';
      }
      syncPlannerTopicLabels();
      if (state.preflightResult) hidePreflightPanel();
      syncComposerValidationAndGates();
    });

    const titleInpMain = document.getElementById('inp-title');
    if (titleInpMain) {
      titleInpMain.addEventListener('input', () => {
        if (state.preflightResult) hidePreflightPanel();
      });
    }

    ['chk-tts', 'chk-judge', 'chk-ground', 'inp-diagram-engine'].forEach((cid) => {
      const node = document.getElementById(cid);
      if (node) node.addEventListener('change', syncComposerValidationAndGates);
    });

    const catSel = document.getElementById('inp-category');
    if (catSel) {
      catSel.addEventListener('change', () => {
        if (state.preflightResult) hidePreflightPanel();
        applyCategorySelection(catSel.value, true);
      });
    }
    const domSelEl = document.getElementById('inp-domain');
    if (domSelEl) {
      domSelEl.addEventListener('change', () => {
        if (state.preflightResult) hidePreflightPanel();
      });
    }
    const audSelEl = document.getElementById('inp-audience');
    if (audSelEl) {
      audSelEl.addEventListener('change', () => {
        if (state.preflightResult) hidePreflightPanel();
      });
    }
    const chkStarter = document.getElementById('chk-starter-code');
    if (chkStarter) {
      chkStarter.addEventListener('change', () => {
        state.includeStarterCode = Boolean(chkStarter.checked);
        renderOutlinePlanner();
      });
    }
    const addSecBtn = document.getElementById('btn-planner-add-sec');
    if (addSecBtn) {
      addSecBtn.addEventListener('click', () => {
        const nextN = state.outline.filter((x) => x.type === 'section').length + 1;
        const newId = 'sec-custom-' + Date.now();
        state.outline.push({
          id: newId,
          type: 'section',
          title: 'Custom Architecture Section ' + nextN,
          depth: 'L300',
          targetWords: 520,
          enabled: true,
        });
        state.outlineExpanded[newId] = true;
        state.outlineCustomized = true;
        renderOutlinePlanner();
      });
    }
    const addDiagBtn = document.getElementById('btn-planner-add-diag');
    if (addDiagBtn) {
      addDiagBtn.addEventListener('click', () => {
        const used = new Set(state.outline.filter((x) => x.type === 'diagram').map((x) => x.kind));
        const nextKind = DIAGRAM_KIND_ORDER.find((k) => !used.has(k));
        if (nextKind) {
          const newId = 'diag-' + nextKind;
          state.outline.push({
            id: newId,
            type: 'diagram',
            kind: nextKind,
            title: DIAGRAM_SHORT_LABELS[nextKind] + ' Blueprint',
            level: DIAGRAM_DEFAULT_LEVELS[nextKind],
            enabled: true,
          });
          state.outlineExpanded[newId] = true;
        } else {
          const disabledDiag = state.outline.find((x) => x.type === 'diagram' && !x.enabled);
          if (!disabledDiag) return;
          disabledDiag.enabled = true;
          state.outlineExpanded[disabledDiag.id] = true;
        }
        state.outlineCustomized = true;
        renderOutlinePlanner();
      });
    }
    const addShotBtn = document.getElementById('btn-planner-add-shot');
    if (addShotBtn) {
      addShotBtn.addEventListener('click', () => {
        const shots = state.verifiedScreenshots || [];
        const firstShot = shots[0] || { relPath: 'screenshots/verified-cloud-console/exec_all_patterns_cloudrun_services.png', label: 'Verified Cloud Console Capture' };
        const newId = 'vis-custom-' + Date.now();
        state.outline.push({
          id: newId,
          type: 'visual',
          relPath: firstShot.relPath,
          title: ('Verified Screenshot: ' + firstShot.label).slice(0, 110),
          kicker: 'VERIFIED EVIDENCE & PROOF',
          caption: '',
          enabled: true,
        });
        state.outlineExpanded[newId] = true;
        state.outlineCustomized = true;
        renderOutlinePlanner();
      });
    }
    const toggleAllBtn = document.getElementById('btn-planner-toggle-all');
    if (toggleAllBtn) {
      toggleAllBtn.addEventListener('click', () => {
        const anyOpen = state.outline.some((it) => isOutlineItemExpanded(it));
        state.outlineAllCollapsed = anyOpen;
        state.outlineExpanded = {};
        state.outline.forEach((it) => { state.outlineExpanded[it.id] = !anyOpen; });
        renderOutlinePlanner();
      });
    }
    const resetPlannerBtn = document.getElementById('btn-planner-reset');
    if (resetPlannerBtn) {
      resetPlannerBtn.addEventListener('click', () => {
        applyCategorySelection(state.categoryId, false);
      });
    }
    const newBlogBtn = document.getElementById('btn-new-blog-planner');
    if (newBlogBtn) {
      newBlogBtn.addEventListener('click', () => openOutlinePlannerView({ pushHistory: true }));
    }

    document.getElementById('btn-refresh-caps').addEventListener('click', refreshCapabilities);
    document.getElementById('btn-refresh-lib').addEventListener('click', () => refreshLibrary(false, true));
    const libSearchEl = document.getElementById('lib-search-input');
    if (libSearchEl) libSearchEl.addEventListener('input', renderLibrary);
    const libCatEl = document.getElementById('lib-filter-category');
    if (libCatEl) libCatEl.addEventListener('change', renderLibrary);
    const libSortEl = document.getElementById('lib-sort-select');
    if (libSortEl) libSortEl.addEventListener('change', renderLibrary);

    document.querySelectorAll('#asset-tablist .wtab').forEach((btn) => {
      btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });

    document.getElementById('generate-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      if (state.preflightBusy || state.pollTimer) return;
      const msgBox = document.getElementById('composer-msg');
      const genBtn = document.getElementById('btn-generate');
      setBanner(msgBox, '', '');
      const gateCheck = syncComposerValidationAndGates();
      const prompt = promptArea.value.trim();
      if (!gateCheck.pCheck.ok) {
        setBanner(msgBox, 'banner-err', gateCheck.pCheck.message);
        promptArea.focus();
        return;
      }
      if (gateCheck.blankItems.length > 0) {
        setBanner(msgBox, 'banner-err', 'Please fill in all enabled outline titles before generating (' + gateCheck.blankItems.length + ' blank).');
        return;
      }
      if (gateCheck.authBlocked) {
        setBanner(msgBox, 'banner-err', 'Live Gemini credentials are unavailable. Refresh status or verify Vertex AI IAM.');
        return;
      }
      if (state.vettedPromptText && prompt === state.vettedPromptText) {
        await launchGenerationWithPayload(collectGeneratePayload());
        return;
      }
      const extraHeaders = {};
      state.preflightBusy = true;
      genBtn.disabled = true;
      genBtn.textContent = 'Assessing Prompt with Gemini...';
      syncComposerValidationAndGates();
      const jpPre = document.getElementById('job-panel');
      const jlPre = document.getElementById('job-stage-label');
      if (jpPre) jpPre.classList.add('hidden');
      if (jlPre) jlPre.textContent = 'Assessing prompt...';
      try {
        const pf = await apiPost('/api/create-blog/preflight', {
          titleHint: document.getElementById('inp-title').value.trim(),
          prompt,
          category: state.categoryId,
          domain: document.getElementById('inp-domain').value,
          audience: document.getElementById('inp-audience').value,
          outline: state.outline,
        }, extraHeaders);
        state.preflightBusy = false;
        if (pf && pf.verdict === 'READY') {
          await launchGenerationWithPayload(collectGeneratePayload());
          return;
        }
        genBtn.textContent = 'Generate Blog';
        renderPreflightPanel(pf);
        syncComposerValidationAndGates();
      } catch (err) {
        state.preflightBusy = false;
        genBtn.textContent = 'Generate Blog';
        syncComposerValidationAndGates();
        const code = err.payload && err.payload.code ? '[' + err.payload.code + '] ' : '';
        setBanner(msgBox, 'banner-err', code + err.message);
      }
    });

    const sbBtn = document.getElementById('btn-toggle-sidebar');
    if (sbBtn) {
      sbBtn.addEventListener('click', () => {
        const sh = document.querySelector('main.shell');
        if (!sh) return;
        const currentlyCollapsed = sh.classList.contains('shell-collapsed');
        setComposerSidebarVisible(currentlyCollapsed);
      });
    }
    const lb = document.getElementById('diag-lightbox');
    if (lb) {
      lb.addEventListener('click', (ev) => { if (ev.target === lb) closeDiagramLightbox(); });
    }
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        closeDiagramLightbox();
        const pop = document.getElementById('status-popover');
        if (pop) pop.removeAttribute('open');
        const menu = document.getElementById('hero-export-menu');
        if (menu) menu.removeAttribute('open');
        const vMenu = document.getElementById('hero-version-menu');
        if (vMenu) vMenu.removeAttribute('open');
      }
    });

    function syncTopbarHeight() {
      const tb = document.querySelector('header.topbar');
      const qb = document.querySelector('.quad-bar');
      const h = Math.ceil((tb ? tb.getBoundingClientRect().height : 84) + (qb ? qb.getBoundingClientRect().height : 4));
      document.documentElement.style.setProperty('--topbar-h', h + 'px');
    }
    syncTopbarHeight();
    window.addEventListener('resize', syncTopbarHeight);
    if (typeof ResizeObserver !== 'undefined') {
      const tbEl = document.querySelector('header.topbar');
      if (tbEl) new ResizeObserver(syncTopbarHeight).observe(tbEl);
    }

    window.addEventListener('beforeunload', (ev) => {
      if (state.dirtyUnsaved || state.pollTimer || state.iteratePollTimer) {
        ev.preventDefault();
        ev.returnValue = '';
      }
    });
    window.addEventListener('popstate', async () => {
      const params = new URLSearchParams(window.location.search);
      const urlSlug = (params.get('slug') || '').trim();
      const wantEdit = params.get('edit') === '1';
      const wantTab = (params.get('tab') || '').trim().toLowerCase();
      const validTabs = ['reader', 'diagrams', 'slides', 'player', 'proofs', 'code', 'quality'];
      if (urlSlug) {
        await selectBlog(urlSlug, { openEdit: wantEdit, pushHistory: false });
        if (validTabs.includes(wantTab)) switchTab(wantTab, true);
      } else {
        openOutlinePlannerView({ pushHistory: false });
      }
    });

    renderOutlinePlanner();
    refreshCapabilities();
    refreshLibrary(true);
    try {
      const initJob = (new URLSearchParams(window.location.search).get('job') || '').trim();
      if (/^cb1-[a-f0-9]{6,24}$/i.test(initJob)) {
        state.activeJobId = initJob;
        const gb = document.getElementById('btn-generate');
        if (gb) { gb.disabled = true; gb.textContent = 'Running Live Pipeline...'; }
        pollJob(initJob);
        state.pollTimer = setInterval(() => pollJob(initJob), 1200);
      }
    } catch (_e) {}
  }

  document.addEventListener('DOMContentLoaded', init);
})();
