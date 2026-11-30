/* Small, escaped Markdown subset for assistant replies. No model HTML or URLs execute. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CradleResponse = api;
})(typeof window === 'undefined' ? this : window, function () {
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function safeSourceUrl(value) {
    try { const u = new URL(value); return u.protocol === 'https:' && !u.username && !u.password ? u.href : ''; }
    catch { return ''; }
  }
  function citation(source, sourceIndex, messageIndex) {
    return `<button type="button" class="citation" data-source-message="${messageIndex}" data-source-index="${sourceIndex}" aria-label="Source ${sourceIndex + 1}: ${escape(source.title)}" aria-haspopup="dialog" title="${escape(source.title)}">${sourceIndex + 1}</button>`;
  }
  function formatAnswer(text, sources = [], messageIndex = 0) {
    const used = new Set();
    const inline = (value, depth = 0) => {
      if (depth > 4) return escape(value);
      // Tokenize the original text before adding markup, so source titles/attributes are never reparsed.
      const pattern = /\*\*([^*\n]+)\*\*|__([^_\n]+)__|`([^`\n]+)`|\[([^\]\n]+)\]/g;
      let out = '', offset = 0;
      for (const match of value.matchAll(pattern)) {
        out += escape(value.slice(offset, match.index));
        if (match[1] || match[2]) out += '<strong>' + inline(match[1] || match[2], depth + 1) + '</strong>';
        else if (match[3]) out += '<code>' + escape(match[3]) + '</code>';
        else {
          const ids = match[4].split(/\s*[,;]\s*/);
          const indices = ids.map(id => sources.findIndex(s => s.id === id));
          if (indices.every(i => i >= 0)) out += indices.map(i => { used.add(i); return citation(sources[i], i, messageIndex); }).join('');
          else out += escape(match[0]);
        }
        offset = match.index + match[0].length;
      }
      return out + escape(value.slice(offset));
    };
    let html = '', paragraph = [], list = [], listKind = '';
    const flushParagraph = () => { if (paragraph.length) { html += '<p>' + inline(paragraph.join(' ')) + '</p>'; paragraph = []; } };
    const flushList = () => { if (list.length) { html += `<${listKind}>` + list.map(x => '<li>' + inline(x) + '</li>').join('') + `</${listKind}>`; list = []; listKind = ''; } };
    for (const line of String(text ?? '').replace(/\r\n?/g, '\n').split('\n')) {
      const trimmed = line.trim(), item = trimmed.match(/^(?:([-*•])\s+|\d+[.)]\s+)(.*)$/), heading = trimmed.match(/^#{1,6}\s+(.+)$/);
      if (!trimmed) { flushParagraph(); flushList(); }
      else if (item) { flushParagraph(); const kind = item[1] ? 'ul' : 'ol'; if (listKind && listKind !== kind) flushList(); listKind = kind; list.push(item[2]); }
      else if (heading) { flushParagraph(); flushList(); html += '<h3>' + inline(heading[1]) + '</h3>'; }
      else { flushList(); paragraph.push(trimmed); }
    }
    flushParagraph(); flushList();
    const remaining = sources.flatMap((s, i) => used.has(i) ? [] : [citation(s, i, messageIndex)]);
    if (remaining.length) html += '<div class="reference-chips"><span>References</span> ' + remaining.join('') + '</div>';
    return html;
  }
  return {formatAnswer, safeSourceUrl};
});
