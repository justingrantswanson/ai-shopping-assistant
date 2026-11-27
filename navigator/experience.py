"""Shopper presentation and bounded, evidence-derived conversation actions.

Actions are built by the server. The model may select IDs, never write executable
actions, URLs, prices, or filter patches. No extra model call is made for chips.
"""
import re
from .schema import Filters, Intent, SIZES

STARTERS = (
    "What should I pack for a weekend away?",
    "Help me dress for a casual dinner",
    "Find shirts under $80",
    "How should I care for knitwear?",
)
PACKING_CHECKLIST_QUERY = "Make a concise weekend packing checklist."


def starter_intent(query):
    """Exact server-authored, standalone requests need no model to infer their route.

    No keyword routing: additions, references and other free text use OpenAI.
    This skips interpretation only; retrieval, relevance and filters still apply.
    """
    routes = dict(zip(STARTERS, ('both', 'both', 'products', 'guides')))
    routes[PACKING_CHECKLIST_QUERY] = 'both'
    route = routes.get(query.strip())
    if route is None:
        return None
    filters = Filters(category='shirts', max_price=79.99) if query.strip() == STARTERS[2] else Filters()
    return Intent(route=route, resolved_request=query.strip(), content_query=query.strip(),
                  product_query=query.strip(), filters=filters)


def guide_action_excerpts(action, articles):
    """Resolve a read chip only against its parent turn's approved source records."""
    aid = str(action.get('id', '')).removeprefix('guide-')
    if not action.get('id', '').startswith('guide-'):
        return []
    return [a for a in articles if a['article_id'] == aid]
PRODUCT_NAMES = {"tops":"Everyday Tee", "shirts":"Relaxed Shirt", "trousers":"Everyday Trouser",
                 "shorts":"Weekend Short", "knitwear":"Soft Knit", "jackets":"Light Layer Jacket"}


def product_name(product):
    return f"{product['material'].title()} {PRODUCT_NAMES[product['category']]}"


def product_price(product):
    prices = [v['price_cents'] for v in product['variants']]
    return ("From " if len(set(prices)) > 1 else "") + f"${min(prices)/100:,.2f}"


def ordered_variants(product):
    return sorted(product['variants'], key=lambda v:SIZES.index(v['size']))


def shopper_answer(answer, articles, products):
    """Map validated identifiers to human-readable titles without modifying trace text."""
    names = {p['product_id']:product_name(p) for p in products}
    article_ids = {a['article_id'] for a in articles}
    # Escape markdown punctuation in source names; do not insert generated links or HTML.
    def replace(match):
        if match.group(1) in article_ids:
            return ''
        name = names.get(match.group(1), 'Source unavailable')
        name = re.sub(r'([\\`*_{}\[\]()<>#!|])', r'\\\1', name)
        return f"({name})"
    text = re.sub(r'\[?\b((?:A\d{2}|P\d{3}))\b\]?', replace, answer)
    # Keep older responses readable as a compact paragraph after a UI upgrade.
    text = re.sub(r'(?m)^\s*(?:[-*•]|\d+[.)])\s+', '', text)
    text = re.sub(r'\s+', ' ', text)
    return re.sub(r' +([.,;:!?])', r'\1', text).strip()


def result_overview(articles, products, mode):
    """Factual compact fallback that describes exactly the result branches present."""
    pieces = []
    if products:
        categories = list(dict.fromkeys(p['category'] for p in products))
        pieces.append('Explore matching ' + ', '.join(categories) + ' and compare the available options below.')
    elif mode != 'content':
        pieces.append('No pieces match your current filters.')
    # Without a generated answer there are no validated citations to display.
    # Keep retrieved-only guide titles in diagnostics, not in a second reading list.
    if mode == 'content':
        pieces.append('The written answer is currently unavailable. Please try again.' if articles
                      else 'No related guidance was found. Try a different wardrobe question.')
    return ' '.join(pieces)


def guide_preview(text, limit=145):
    text = re.sub(r'(?m)^#{1,6} .*\n?', '', text)
    plain = re.sub(r'[#*_`]', '', guide_text(text))
    plain = re.sub(r'\s+', ' ', plain).strip()
    return plain if len(plain) <= limit else plain[:limit].rsplit(' ', 1)[0] + '…'


def guide_text(text):
    """Editorial reader view; retain original technical source text in the manifest/index."""
    boilerplate = re.compile(
        r'\b(?:demo|prototype|fictional|demonstration|semantic ranking|hard filters|'
        r'future iterations|evaluation|judge score|generation step|API connection|'
        r'stored catalog facts|source record|sample rows|sample information)\b', re.I)
    replacements = {
        'For the Studio Sample weekend capsule,': 'For a weekend capsule,',
        'In this sample collection, a': 'A',
        'In the sample wardrobe, a': 'A',
        'In the sample wardrobe, this': 'This',
        'in the sample wardrobe': 'in your wardrobe',
        'For this sample capsule,': 'For a compact capsule,',
        'A sample knitwear rotation': 'A small knitwear rotation',
        'A sample casual-office outfit': 'A casual-office outfit',
        'sample packing formula': 'packing example',
        'sample product': 'product',
        'sample catalog': 'catalog',
    }
    for old,new in replacements.items():
        text = text.replace(old,new)
    paragraphs=[]
    for paragraph in text.split('\n\n'):
        if paragraph.lstrip().startswith('#'):
            paragraphs.append(paragraph)
            continue
        sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z])',paragraph)
        kept=[s for s in sentences if not boilerplate.search(s)
              and not s.startswith(('If the user asks','Unsupported requests are included','Reviewers should inspect'))]
        if kept: paragraphs.append(' '.join(kept))
    return '\n\n'.join(paragraphs)


def conversation_filters(previous, inferred, explicit, controls=None, *, category_action="preserve"):
    values = Filters.model_validate(previous or {}).model_dump()
    if category_action == "clear":
        values["category"] = None
    if category_action == "replace" and inferred.category is None:
        raise ValueError("Replacing a category requires the requested category")
    # Current explicit statements beat inferred preferences from conversation.
    for filters in (inferred, explicit):
        values.update({k:v for k,v in filters.model_dump().items() if v is not None and k != 'in_stock'})
    if controls is not None:
        values.update({k:v for k,v in controls.model_dump().items() if v is not None})
    return Filters(**values)


def follow_up_filters(action, current=None):
    """Use today's selected filters, changing only what the clicked chip promises."""
    values = Filters.model_validate(current or {}).model_dump()
    patch = action.get('filter_patch')
    if patch is None:
        # Existing session chips may predate patches; never restore their snapshot.
        old = action.get('filters', {})
        key = action.get('id', '')
        patch = ({'category':old.get('category')} if key.startswith('category-') else
                 {'max_price':old.get('max_price')} if key == 'budget' else
                 {'max_price':None} if key == 'clear-budget' else {})
    values.update(patch)
    return Filters.model_validate(values).model_dump()


def follow_up_candidates(query, articles, products, filters, mode):
    candidates = []
    def add(key, label, prompt, patch=None):
        candidates.append({'id':key, 'label':label, 'query':prompt[:1500],
                           'filter_patch':patch or {}})
    if 'pack' in query.lower() or 'weekend' in query.lower():
        add('packing', 'Make a packing checklist', PACKING_CHECKLIST_QUERY)
    categories = list(dict.fromkeys(p['category'] for p in products))
    for category in categories[:2]:
        add('category-'+category, 'Explore '+category, f'Show {category}. Shopping context: {query}',
            {'category':category})
    seen = set()
    for a in articles:
        aid = a['article_id']
        if aid not in seen and len(seen) < 2:
            title = a.get('title', 'Wardrobe guide')
            add('guide-'+aid, 'Read: '+title, f'Explain the advice in the guide titled {title}.')
            seen.add(aid)
    # Offer a lower price only when a currently returned eligible variant can satisfy it.
    prices = [v['price_cents'] for p in products for v in p['variants']]
    if prices and len(set(prices)) > 1:
        budget = sorted(set(prices))[0] / 100
        add('budget', f'Options up to ${budget:g}', f'Show options up to ${budget:g} per item. Shopping context: {query}',
            {'max_price':budget})
    if not products and mode != 'content' and filters.max_price is not None:
        add('clear-budget', 'Remove the price limit', query, {'max_price':None})
    return candidates


def select_follow_ups(candidates, requested_ids=None):
    allowed = {c['id']:c for c in candidates}
    selected = list(dict.fromkeys(i for i in (requested_ids or []) if i in allowed))[:3]
    if selected:
        return [allowed[i] for i in selected], 'model_selected'
    # Prefer diversity: a category, a guide/checklist, and a useful price refinement.
    selected = candidates[:2]
    extra = next((c for c in candidates if c['id'] in {'budget','clear-budget'}), None)
    if extra and extra not in selected:
        selected.append(extra)
    else:
        selected = candidates[:3]
    return selected, 'rules_fallback'
