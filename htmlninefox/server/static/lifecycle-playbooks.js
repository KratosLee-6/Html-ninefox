/* Playbook (方案库) lifecycle module.
 *
 * A Playbook is a whole client-proposal recipe: layout recipe + preset + palette /
 * font / tone + selected pages + the copy. This module is the human surface for it:
 *   - save an existing Project as a Playbook (name + one-line description)
 *   - list saved Playbooks, delete one
 *   - 一键复用: regenerate the exact artifact as a new Project
 *   - 调整后生成: new brief / palette / font / tone / inherit-copy switch
 *
 * All domain work (validation, capture, apply semantics) lives on the server;
 * this file only reads inputs, calls the HTTP API and renders results.
 */
(function () {
  'use strict';

  let items = [];
  let applyId = '';
  let busy = false;
  let bound = false;
  // 列表整块重绘后要接回去的焦点：{action, id}，在 syncBusy() 里（按钮恢复可用之后）落定。
  let pendingFocus = null;

  const byId = id => document.getElementById(id);
  const intentName = value => (typeof INTENT_LABEL !== 'undefined' && INTENT_LABEL[value]) || value || '—';

  function bind() {
    if (bound) return;
    bound = true;
    const modal = byId('playbook-modal');
    if (modal) modal.addEventListener('pointerdown', event => { if (event.target === modal) close(); });
    const source = byId('playbook-source');
    if (source) source.addEventListener('change', () => {
      const input = byId('playbook-name');
      if (input && (!input.value.trim() || input.dataset.auto === '1')) {
        input.value = source.value || '';
        input.dataset.auto = '1';
      }
    });
    const name = byId('playbook-name');
    if (name) name.addEventListener('input', () => { name.dataset.auto = '0'; });
  }

  function say(text, ok) {
    const status = byId('playbook-status');
    if (!status) return;
    status.classList.toggle('ok', !!ok);
    status.innerHTML = text;
  }

  function syncBusy() {
    const save = byId('playbook-save');
    const source = byId('playbook-source');
    // 忙碌时按钮会被 disabled，浏览器会把焦点丢到 body；先趁焦点还在按钮上记下来。
    if (busy) {
      const active = document.activeElement;
      const host = byId('playbook-list');
      if (active && host && host.contains(active) && active.dataset && active.dataset.action && active.dataset.id) {
        pendingFocus = { action: active.dataset.action, id: active.dataset.id };
      }
    }
    if (save) save.disabled = busy || !source || !source.value;
    const submit = byId('playbook-apply-submit');
    if (submit) submit.disabled = busy;
    document.querySelectorAll('#playbook-list button').forEach(button => { button.disabled = busy; });
    restoreFocus();
  }

  function restoreFocus() {
    if (!pendingFocus) return;
    const host = byId('playbook-list');
    if (!host) { pendingFocus = null; return; }
    const target = [...host.querySelectorAll('button[data-action]')].find(button =>
      button.dataset.action === pendingFocus.action && button.dataset.id === pendingFocus.id);
    if (target) {
      if (target.disabled) return;   // 生成/删除进行中：等 syncBusy 下次把按钮放开再落焦点
      target.focus();
      pendingFocus = null;
      return;
    }
    // 对应卡片已经不在了（删除成功或列表清空）：把焦点交给关闭按钮，而不是丢到 body。
    pendingFocus = null;
    byId('playbook-close')?.focus?.();
  }

  function hideApply(clearId) {
    const card = byId('playbook-apply-card');
    if (card) card.hidden = true;
    if (clearId !== false) applyId = '';
  }

  function fillSources(preferred) {
    const select = byId('playbook-source');
    if (!select) return '';
    const previous = preferred || select.value;
    let projects = [];
    try {
      if (typeof state !== 'undefined' && Array.isArray(state.projects)) projects = state.projects;
    } catch (error) { projects = []; }
    select.innerHTML = projects.length
      ? projects.map(p => `<option value="${esc(p.name)}">${esc(p.name)} · ${esc(intentName(p.intent))} · rev${esc(String(p.revision ?? 0))}</option>`).join('')
      : '<option value="">还没有可存的产物，先生成一个</option>';
    if (previous && projects.some(p => p.name === previous)) select.value = previous;
    else if (projects.length) select.value = projects[0].name;
    const save = byId('playbook-save');
    if (save) save.disabled = !projects.length || busy;
    return select.value;
  }

  function renderList() {
    const host = byId('playbook-list');
    const count = byId('playbook-count');
    if (count) count.textContent = items.length ? `${items.length} 套` : '';
    if (!host) return;
    // 重绘会换掉整块 innerHTML：先记住焦点所在卡片按钮，画完再放回去。
    const active = document.activeElement;
    if (active && host.contains(active) && active.dataset && active.dataset.action && active.dataset.id) {
      pendingFocus = { action: active.dataset.action, id: active.dataset.id };
    }
    if (!items.length) {
      host.innerHTML = '<p class="playbook-empty">还没有方案。先在左边选一个刚生成的产物存下来——版式、主色、字体和文案会整套留住。</p>';
      syncBusy();
      return;
    }
    host.innerHTML = items.map(item => {
      const style = item.style || {};
      const swatch = /^#[0-9a-fA-F]{6}$/.test(style.primary || '') ? style.primary : 'transparent';
      const pages = Array.isArray(item.blocks) && item.blocks.length ? item.blocks.length + ' 页' : '整张模板';
      const used = Number(item.usage_count || 0);
      const tags = Array.isArray(item.tags) && item.tags.length
        ? `<div class="playbook-tags">${item.tags.map(tag => `<span>${esc(tag)}</span>`).join('')}</div>` : '';
      return `<article class="playbook-card" data-playbook-id="${esc(item.id)}">
        <div class="playbook-card-head"><strong>${esc(item.name)}</strong><span class="playbook-usage">${used ? '用过 ' + used + ' 次' : '还没用过'}</span></div>
        ${item.description ? `<p class="playbook-desc">${esc(item.description)}</p>` : ''}
        <div class="playbook-chips"><span>${esc(intentName(item.intent))}</span><span>${esc(pages)}</span>${item.template ? `<span>${esc(item.template)}</span>` : ''}${item.gallery_id ? `<span>${esc(item.gallery_id)}</span>` : ''}${item.source && item.source.kind === 'project' ? '<span>来自项目</span>' : ''}</div>
        <div class="playbook-swatch-row"><i style="background:${esc(swatch)}"></i><span>${style.primary ? esc(style.primary) : '无主色覆盖'}${style.font ? ' · ' + esc(style.font) : ''}${style.tone ? ' · ' + esc(style.tone) : ''}</span></div>
        ${tags}
        <div class="playbook-card-actions">
          <button class="btn btn-primary" type="button" data-action="applyPlaybook" data-id="${esc(item.id)}">一键复用</button>
          <button class="btn btn-secondary" type="button" data-action="adjustPlaybook" data-id="${esc(item.id)}">调整后生成</button>
          <button class="btn btn-danger-ghost" type="button" data-action="deletePlaybook" data-id="${esc(item.id)}">删除</button>
        </div>
      </article>`;
    }).join('');
    syncBusy();
  }

  async function refresh() {
    try {
      const data = await api('/api/playbooks');
      items = Array.isArray(data.items) ? data.items : [];
    } catch (error) {
      items = [];
      flash('方案库加载失败：' + error.message, false);
    }
    if (applyId && !items.some(item => item.id === applyId)) hideApply(true);
    renderList();
    return items;
  }

  async function open(nodeId) {
    bind();
    let pending = null;
    if (nodeId !== null && nodeId !== undefined && nodeId !== '') {
      pending = Number(nodeId);
      if (!Number.isFinite(pending)) pending = null;
    }
    let preferred = '';
    if (pending !== null) {
      const node = (typeof nodes !== 'undefined' ? nodes : []).find(entry => entry.id === pending);
      preferred = node?.data?.project_name || '';
    }
    window.FoxInteraction?.openDialog('#playbook-modal', { initialFocus: '#playbook-source' });
    const saveStatus = byId('playbook-save-status');
    if (saveStatus) saveStatus.textContent = '正在读取…';
    hideApply(true);
    say('选择方案后，点「一键复用」或「调整后生成」。', false);
    try {
      await window.FoxProjects?.load();
    } catch (error) { /* 项目列表加载失败时仍展示已有方案 */ }
    const chosen = fillSources(preferred);
    const nameInput = byId('playbook-name');
    if (nameInput && chosen) {
      nameInput.value = chosen;
      nameInput.dataset.auto = '1';
    }
    if (saveStatus) saveStatus.textContent = chosen
      ? '选好来源、起个名字，就能把整套方案存进方案库。'
      : '还没有可存的产物，先在画布生成一个。';
    await refresh();
  }

  function close() {
    window.FoxInteraction?.closeDialog('#playbook-modal');
  }

  async function submitSave() {
    if (busy) return;
    const project = byId('playbook-source')?.value || '';
    const name = (byId('playbook-name')?.value || '').trim();
    const description = (byId('playbook-desc')?.value || '').trim();
    const setSaveStatus = text => { const node = byId('playbook-save-status'); if (node) node.textContent = text; };
    if (!project) { setSaveStatus('还没有可存的产物，先生成一个。'); return; }
    if (!name) { setSaveStatus('先给方案起个名字。'); return; }
    busy = true;
    syncBusy();
    setSaveStatus('正在把整套方案存入方案库…');
    try {
      const data = await api('/api/playbooks', 'POST', { project: project, name: name, description: description });
      const saved = data.item;
      const pages = Array.isArray(saved.blocks) && saved.blocks.length ? saved.blocks.length + ' 页' : '整张模板';
      setSaveStatus(`✓ 已存入方案库：${saved.name}（${pages}）`);
      const nameInput = byId('playbook-name');
      if (nameInput) { nameInput.value = ''; nameInput.dataset.auto = '0'; }
      const descInput = byId('playbook-desc');
      if (descInput) descInput.value = '';
      flash(`已存为方案：${saved.name}`, true);
      await refresh();
      if (items.some(entry => entry.id === saved.id)) adjust(saved.id);
      setSaveStatus(`✓ 已存入方案库：${saved.name}（${pages}）`);
    } catch (error) {
      setSaveStatus('保存失败：' + error.message);
      flash('存为方案失败：' + error.message, false);
    } finally {
      busy = false;
      syncBusy();
    }
  }

  function adjust(id) {
    const item = items.find(entry => entry.id === id);
    if (!item) return;
    applyId = id;
    const card = byId('playbook-apply-card');
    if (!card) return;
    card.hidden = false;
    const name = byId('playbook-apply-name');
    if (name) name.textContent = item.name;
    const prompt = byId('playbook-apply-prompt');
    if (prompt) prompt.value = item.prompt || '';
    const style = item.style || {};
    const primary = byId('playbook-apply-primary');
    if (primary) primary.value = style.primary || '';
    const font = byId('playbook-apply-font');
    if (font) font.value = style.font || '';
    const tone = byId('playbook-apply-tone');
    if (tone) tone.value = style.tone || '';
    const inherit = byId('playbook-apply-inherit');
    if (inherit) inherit.checked = true;
    say('已填入方案设置：改完点「按以上设置生成」。填了新需求想按新需求写文案，记得取消勾选「沿用方案里的原文案」。', false);
    card.scrollIntoView?.({ block: 'nearest' });
  }

  function cancelAdjust() {
    hideApply(true);
    say('已收起调整面板。', false);
  }

  function submitApply() {
    const item = items.find(entry => entry.id === applyId);
    if (!item) { flash('先在方案卡片上点「调整后生成」', false); return Promise.resolve(null); }
    const body = { inherit_copy: !!byId('playbook-apply-inherit')?.checked };
    const prompt = (byId('playbook-apply-prompt')?.value || '').trim();
    if (prompt) body.prompt = prompt;
    const primary = (byId('playbook-apply-primary')?.value || '').trim();
    if (primary && !/^#[0-9a-fA-F]{6}$/.test(primary)) {
      flash('主色要写成 #RRGGBB 六位十六进制', false);
      return Promise.resolve(null);
    }
    body.primary = primary;
    body.font = byId('playbook-apply-font')?.value || '';
    body.tone = byId('playbook-apply-tone')?.value || '';
    return apply(applyId, body);
  }

  async function apply(id, overrides) {
    if (busy) return null;
    const item = items.find(entry => entry.id === id);
    if (!item) { flash('方案不存在，刷新后再试', false); return null; }
    busy = true;
    syncBusy();
    say(`正在按「${esc(item.name)}」生成…`, false);
    try {
      const data = await api('/api/playbooks/' + encodeURIComponent(id) + '/apply', 'POST', overrides || {});
      let added = '';
      const ws = typeof activeWorkspace === 'function' ? activeWorkspace() : null;
      if (ws) {
        addNode('output', ws.x + ws.w + 80, ws.y + 30, {
          workspaceId: ws.id, title: '方案产物 · ' + item.name, preview_url: data.preview_url,
          project: data.project, project_name: data.project_name, intent: data.intent,
          preset_id: data.preset_id, revision: 0, feedback: [], recipe_run: data.recipe_run,
          verification: data.verification, memory_applied: data.memory_applied,
          playbook_id: data.playbook_id || item.id, playbook_name: item.name,
        });
        if (typeof persistWorkspaceNow === 'function') {
          try { await persistWorkspaceNow(); } catch (error) { /* 画布保存失败不抹掉已生成的产物 */ }
        }
        added = ' · 已加入当前工作区';
      }
      await window.FoxProjects?.load();
      await refresh();
      say(`✓ 已生成 <a href="${esc(data.preview_url)}" target="_blank" rel="noopener">${esc(data.project_name)}</a>${added}`, true);
      flash(`✓ 已按方案「${item.name}」生成新产物：${data.project_name}`, true);
      return data;
    } catch (error) {
      say('生成失败：' + esc(error.message), false);
      flash('方案生成失败：' + error.message, false);
      return null;
    } finally {
      busy = false;
      syncBusy();
    }
  }

  async function remove(id) {
    const item = items.find(entry => entry.id === id);
    if (!item) return;
    if (!window.confirm(`删除方案「${item.name}」？已经生成的产物不会删除。`)) return;
    try {
      await api('/api/playbooks/' + encodeURIComponent(id), 'DELETE');
      if (applyId === id) hideApply(true);
      await refresh();
      flash('已删除方案：' + item.name, true);
    } catch (error) {
      flash('删除方案失败：' + error.message, false);
    }
  }

  function saveFromNode(nodeId) {
    return open(nodeId);
  }

  window.FoxPlaybooks = {
    open, close, refresh, apply, adjust, submitApply, submitSave, saveFromNode, remove, cancelAdjust,
  };
})();
