const {test} = require('node:test');
const assert = require('node:assert/strict');
const {formatAnswer, safeSourceUrl} = require('../cradle/frontend/response-format.js');
const sources = [{id:'LABEL',title:'Recorded care label'}, {id:'W02',title:'Wool detergent guide'}];
test('formats a care response with bold labels, paragraphs and bullets', () => {
 const html = formatAnswer('**Your sweater**\n\n- Hand wash cold. [LABEL]\n- Dry flat.\n\n**Next:** Check the label.', sources, 2);
 assert.match(html, /<p><strong>Your sweater<\/strong><\/p>/);
 assert.match(html, /<ul><li>Hand wash cold\./);
 assert.match(html, /<li>Dry flat\.<\/li><\/ul>/);
 assert.match(html, /data-source-message="2" data-source-index="0"/);
 assert.ok(!html.includes('[LABEL]'));
 assert.match(html, /References.*data-source-index="1"/);
});
test('citation numbering is stable for repeated and grouped references', () => {
 const html = formatAnswer('One [W02]. Two [LABEL, W02]. Three [LABEL].', sources, 0);
 assert.equal((html.match(/data-source-index="1"/g)||[]).length, 2);
 assert.equal((html.match(/data-source-index="0"/g)||[]).length, 2);
 assert.ok(!html.includes('References'));
});
test('unknown source IDs stay plain text instead of creating fake citations', () => {
 const html = formatAnswer('An unsupported claim [W99].', sources, 0);
 assert.match(html, /\[W99\]/);
 assert.ok(!html.includes('data-source-index="99"'));
});
test('model HTML and source titles cannot create markup or event handlers', () => {
 const html = formatAnswer('<img src=x onerror=alert(1)> **<script>alert(2)</script>** [LABEL]', [{id:'LABEL',title:'"><img src=x onerror=alert(3)> **bad**'}], 0);
 assert.ok(!html.includes('<img'));
 assert.ok(!html.includes('<script'));
 assert.match(html, /&lt;img/);
 assert.match(html, /&quot;&gt;&lt;img/);
 assert.ok(!html.includes('<strong>bad</strong>'));
});
test('code, headings and numbered steps remain bounded formatting', () => {
 const html = formatAnswer('## Next steps\n1. Read `label_text`.\n2. **Confirm** details.');
 assert.equal(html, '<h3>Next steps</h3><ol><li>Read <code>label_text</code>.</li><li><strong>Confirm</strong> details.</li></ol>');
});
test('source links only allow valid HTTPS URLs without embedded credentials', () => {
 for (const value of ['javascript:alert(1)','data:text/html,test','http://example.com','https://user:password@example.com','not a URL']) assert.equal(safeSourceUrl(value), '');
 assert.equal(safeSourceUrl('https://example.com/care'), 'https://example.com/care');
});
