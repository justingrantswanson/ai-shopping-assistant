"""Reproduce the fictional, AI-assisted Studio Sample demonstration dataset.

This is original demo copy, not third-party reporting, medical advice, or a live catalog.
Run from the repository root. Existing data is replaced only with --overwrite.
"""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ARTICLES = [
    ("A01", "A compact weekend travel wardrobe", "travel capsule packing",
     "For the Studio Sample weekend capsule, pack three tops, two bottoms and one light jacket. Choose two neutral colors and one accent so the pieces can be combined without planning a separate outfit for every activity. Wear the bulkiest layer in transit and use the lighter pieces as interchangeable layers. This is a sample packing formula rather than a universal rule.",
     "Start with the trip itinerary: travel, a casual dinner and daytime walking. A cotton tee covers relaxed periods, a button-front shirt changes the look for dinner, and a light jacket adds a removable layer. Repeating trousers is part of this capsule; changing the top is enough to create another combination. If the itinerary includes a formal event, replace one casual outfit with the specific items that event requires.",
     "Check each garment's care label before choosing it for a trip. A compact wardrobe works best when the pieces can be cared for with the facilities you expect to have. Add a spare top if laundry is unavailable, and make room for necessary underwear and socks outside this six-piece example. Test the combinations at home before packing rather than assuming every item coordinates."),
    ("A02", "Choosing a summer shirt", "summer linen shirts",
     "In this sample collection, a linen shirt is the relaxed option for a warm-weather outfit. Compare the actual fabric, fit and opacity rather than relying on the word summer in a product name. A roomy cut can be layered over a tee, while a closer cut may work better tucked into trousers. The final choice depends on the look and activities you prefer.",
     "Look at the material field to distinguish linen, cotton and blends. Natural creasing is part of the visual character of a linen outfit; if a crisp finish is essential, choose a different style or plan for garment care. The catalog description does not establish an exact breathability rating. We do not infer performance certifications from fabric names.",
     "For a simple outfit, combine a neutral shirt with shorts or light-colored trousers. Try it both open over a tee and buttoned to decide whether its length works in each arrangement. Check the listed size and the particular variant's stock before treating a recommendation as available. The demonstration catalog supplies fictional availability, so no listing is a purchase offer."),
    ("A03", "How to check a trouser fit", "trousers fit waist inseam",
     "Check trousers while standing, sitting and walking. The waistband should stay in place without relying on a tightly cinched belt, and the seat should allow your normal movement. Look for obvious pulling at the pockets or restricted movement when sitting. A letter size alone cannot guarantee this fit.",
     "Measure the waist and inseam of a pair you already like, then compare them with a retailer's actual size guide. Our sample catalog contains letter sizes but no body measurements or universal size conversion. It therefore cannot tell you that medium fits a particular waist measurement. Ask for the missing measurements instead of treating the letter as a precise specification.",
     "Trouser length is a styling choice as well as a fit consideration. Try the hem with the shoes you intend to wear, since the visual effect changes with the shoe shape. If you plan to tailor the hem, check whether the garment construction permits your intended alteration. Do not assume a product includes tailoring or stretch unless its source record says so."),
    ("A04", "Building a casual office outfit", "office smart casual",
     "A sample casual-office outfit starts with trousers, a simple top and a light outer layer. A button-front shirt can replace the tee when you want a more structured appearance. Use a limited palette to make the pieces easy to repeat during the week. Actual workplace expectations take priority over this general example.",
     "Begin with the most formal part of the day, such as a client meeting, and make sure the base outfit suits it. Layers can then adapt the outfit for the commute or a less formal afternoon. A knit cardigan or overshirt changes the silhouette without requiring a complete outfit change. Keep the garment descriptions in view so that recommendations do not imply features absent from the catalog.",
     "Check ease of movement at a desk and whether the pieces work when the outer layer is removed. Choose care routines you can realistically maintain between wears. If the workplace specifies uniforms, protective clothing or a formal dress code, this collection does not establish compliance. The assistant should explain that limitation instead of presenting casual pieces as certified workwear."),
    ("A05", "Layering without extra bulk", "layering knitwear jacket",
     "Build a layered outfit from a comfortable base, an optional middle layer and an outer layer with enough room. In the sample wardrobe, this might be a cotton tee, a fine knit and a light jacket. Each layer should remain comfortable when you move your arms. If the jacket pulls or the middle layer bunches, change the proportions.",
     "Try the complete combination before choosing a jacket size. A jacket that fits over a tee may feel different over knitwear, so a size recommendation needs the relevant measurements and fit preferences. This catalog does not contain those measurements. The assistant can find available letter sizes, but it cannot promise a particular layered fit.",
     "Separate styling from weather protection. A lightweight jacket label does not prove waterproofing, insulation or wind resistance. Only describe performance characteristics explicitly present in a source record. Remove a layer when the setting changes, and choose fabrics according to the garment's instructions and your comfort rather than a model-generated temperature rating."),
    ("A06", "Reading a garment care label", "care wash label",
     "Read the care label attached to the actual garment before washing or drying it. A fabric name alone does not capture the effects of dyes, trims, linings or construction. If the label and a general guide disagree, follow the garment-specific instructions. The sample catalog's material field is not a substitute for a care label.",
     "Separate decisions about washing, drying, ironing and professional cleaning. A product described as cotton does not automatically authorize tumble drying or a particular wash temperature. The assistant should not invent these instructions when they are absent. Ask for a photograph or transcription of the label if garment-specific interpretation is needed.",
     "Before travel or repeated use, consider whether you can follow the required care routine. Choosing simpler care may be convenient, but verify that convenience against the actual product details. This demo includes general clothing guidance rather than laundry guarantees or repair services. For a valuable or delicate garment, seek advice from a qualified garment-care professional when the label is unclear."),
    ("A07", "Understanding clothing materials", "cotton linen merino recycled polyester",
     "The material field describes the fiber composition recorded for a sample product. Cotton, linen, merino wool and recycled polyester are different materials, but the name alone does not specify every property of the finished garment. Construction, fabric weight and finishing can change the wearing experience. Compare the supplied features rather than assuming a performance result.",
     "A blend should be described as a blend, not as a pure version of one of its fibers. Our fictional catalog uses simple material labels for demonstration and is not a laboratory-tested product database. It does not establish hypoallergenic status, ultraviolet protection or waterproof ratings. Those requests require additional evidence and should not be answered from fiber names alone.",
     "For shopping, first choose the use case and then compare material, cut, care requirements and availability. If an exact composition matters, consult a real product specification before purchase. A recommendation may explain how a recorded feature relates to a request, but it should preserve uncertainty about unrecorded properties. The catalog's prices and stock are illustrative."),
    ("A08", "A simple color palette", "color neutral navy cream olive",
     "For this sample capsule, use navy and cream as the base colors and olive as an optional accent. This keeps the number of combinations manageable while leaving room for personal preference. A palette is a planning tool, not a rule about which colors anyone is allowed to wear. Other combinations can work just as well for a different wardrobe.",
     "Start by laying out the pieces together in ordinary light. Consider the overall contrast between the top, bottom and outer layer. Similar color names across brands do not guarantee an exact match, and screen settings can alter how images appear. The sample catalog only supplies color labels, so the assistant should not promise an identical shade.",
     "When adding a piece, check whether it works with at least two existing combinations you actually wear. If an accent item only fits one rare occasion, decide whether that is worth its place in the wardrobe. Personal style and practical use should guide the choice. No color recommendation in this demo is based on a trained personal profile or analysis of the user's appearance."),
    ("A09", "Shopping with a fixed budget", "budget price under filters",
     "Set a maximum price before comparing products, and distinguish a per-item budget from a total outfit budget. In this demo, the maximum-price control applies to each matching variant. It does not calculate a combined basket, tax, shipping or discounts. If the request is for an entire outfit under a total budget, the assistant should explain that limitation.",
     "Compare only variants that meet the requested size, stock and price conditions at the same time. A low price on an unavailable size does not make a different size eligible. Our sample uses variant-level prices specifically to demonstrate this distinction. Product cards are built from the stored catalog facts after filters are applied.",
     "If nothing qualifies, report that no item meets the current conditions rather than silently relaxing them. The user can then choose to raise the budget, change the size or broaden the category. All prices here are fictional USD amounts for a static dataset. They should never be presented as current offers from an actual retailer."),
    ("A10", "A small knitwear rotation", "knitwear cardigan sweater",
     "A sample knitwear rotation can include one simple crewneck and one cardigan. The crewneck works as a single visible layer, while the cardigan can be opened or removed as the setting changes. Choose silhouettes that work over your usual base layers. The number of pieces is a demonstration choice rather than a wardrobe requirement.",
     "Check sleeve length, shoulder position and comfort over the intended shirt or tee. A fiber name does not establish whether a garment will feel comfortable for a particular person. Review the care label and any verified product measurements before making a real purchase. Our catalog supplies only the features explicitly recorded in the sample rows.",
     "To reduce unnecessary duplication, compare a potential addition with the items already in the rotation. A different neckline or layering role may be more useful than another nearly identical piece. Store and care for knitwear according to its own instructions. The assistant should not invent claims about shrinkage, durability or skin sensitivity from the description alone."),
    ("A11", "Choosing shorts for everyday outfits", "shorts summer casual",
     "Choose everyday shorts according to your preferred silhouette, activities and the rest of the outfit. In the sample wardrobe, a simple cotton short pairs with a tee, while a linen short can be combined with a button-front shirt. These are styling examples rather than universal rules. Decide whether a relaxed or more structured look suits the occasion.",
     "Check the rise, leg opening and inseam using actual measurements when available. Our catalog does not include inseams, so the assistant cannot promise a specific length or compare five-inch and seven-inch versions. A letter size is only a filter within the fictional catalog. It is not a measurement of the person wearing the item.",
     "Everyday shorts are not automatically swimwear, sports equipment or protective clothing. A product must explicitly be described for a specialized use before it is recommended on that basis. Confirm the exact variant's price and stock, and show no match when the requested conditions cannot be met. The catalog supports discovery but does not take orders."),
    ("A12", "Planning an outfit for a casual dinner", "dinner evening shirt trousers",
     "For a casual dinner in the sample wardrobe, combine a button-front shirt with trousers and add a light jacket if you want an extra layer. A simple knit can replace the shirt for another silhouette. Keep the choice consistent with the venue and your comfort. The guide does not establish a restaurant's dress code.",
     "Try the outfit sitting down as well as standing, since dinner involves both. Decide whether the shirt looks better tucked or untucked with those particular trousers. Review the actual lengths and proportions rather than assuming every shirt works in both ways. The sample product records do not include detailed measurements.",
     "Use the same pieces in another combination to avoid buying for a single evening when that is not your goal. A jacket from a travel capsule may work here, provided it suits the venue. If a formal dress code is specified, ask for its requirements and search an appropriate collection. This sample collection does not include suits, eveningwear or formal footwear."),
    ("A13", "Comparing a tee and a button-front shirt", "tee shirt neckline buttons",
     "A tee and a button-front shirt can serve different roles in the same compact wardrobe. A tee is a simple base layer, while a shirt offers an opening and collar that can change the overall appearance. Either may be styled casually depending on cut and context. The catalog categories help narrow the search, but do not determine the user's style.",
     "Compare the neckline, sleeve shape and intended layering role. A shirt worn open over a tee requires room for the layer beneath it. Check actual garment measurements for fit rather than assuming that the same letter size is equivalent across product types. This demo only filters sizes already recorded in its fictional inventory.",
     "If the user asks for a specific fabric, keep that request visible in the evidence and product description. Fabric matching in the first prototype relies on semantic ranking and the displayed material field; the hard filters are price, size, category and stock. Inspect those material details before selecting a product. Future iterations can add exact material filters."),
    ("A14", "A light jacket for a travel capsule", "travel jacket pockets lightweight",
     "In a compact travel wardrobe, a light jacket adds a removable layer and changes the look of the base outfit. Choose one that works over the tops you plan to pack. The fictional collection includes simple jacket shapes with explicitly recorded details such as pockets. It does not provide laboratory performance measurements.",
     "A light jacket is not necessarily a rain jacket. Do not infer waterproofing, a temperature range or wind protection from the word light. If those features matter, ask for a verified product specification or show that the available collection lacks the evidence. The assistant should keep that distinction clear in both its answer and recommendations.",
     "Consider how the jacket looks when carried, worn open and worn closed. Try arm movement with any middle layer you intend to use. Check the matching variant's size and stock instead of using availability from another size. A good recommendation combines the requested use with recorded facts and explains the limits of the sample information."),
    ("A15", "Checking stock and size together", "stock variant size availability",
     "Stock belongs to a specific product variant. A shirt in size medium can be unavailable while the same design in small is in stock. The sample catalog stores these rows separately so the assistant can filter the actual combination requested. Product-level availability alone would hide this distinction.",
     "When a size is selected, only matching variant rows should appear on a product card. The price shown must also come from one of those eligible rows. If no size is selected, a card can show the available sizes and a starting price across its eligible variants. That starting price is not a promise that every size has the same price.",
     "If no variant qualifies, show a no-match result. Changing a size or including out-of-stock variants must be an explicit user choice, not an invisible fallback. This dataset is static and fictional; it cannot predict restocks or reserve an item. The assistant has no checkout, inventory feed or purchase capability in this prototype."),
    ("A16", "Using existing clothes before adding more", "wardrobe edit versatile repeat",
     "Begin a wardrobe edit by identifying the combinations you actually wear. Group pieces by useful roles such as base tops, bottoms and removable layers. Note which roles have gaps and which have several near-duplicates. The purpose is to make decisions clearer, not to reach a prescribed number of possessions.",
     "Try potential combinations before adding a new item. A piece that coordinates in theory may feel awkward because of length, proportion or your own preference. Record those preferences in ordinary language so a shopping request can be more specific. This prototype remembers the current conversation but does not train a persistent personal style model.",
     "When searching the sample catalog, explain what job the new item should perform and add the hard constraints that matter. For example, specify trousers in size medium below a per-item budget. Review recommendations against your existing clothes and actual measurements. The system can organize evidence and choices, but it does not know your closet unless you describe it."),
    ("A17", "Reading a product recommendation critically", "recommendation evidence product facts",
     "A useful recommendation explains which recorded features connect a product to the request. It should distinguish those facts from subjective styling suggestions. A name, material and category are evidence about the sample record; they are not proof of quality or long-term performance. This prototype ranks matches to a request rather than predicting purchases from a behavioral history.",
     "Review the product card for exact eligible sizes, prices and stock. Those fields come from SQLite, not from the generated prose. The answer may discuss the general choice, but unsupported product IDs or source references are rejected. Citation validation checks identity and access to evidence; it does not by itself prove that every sentence is correct.",
     "For that reason, evaluation also checks whether the answer is supported by the retrieved text and whether it addresses the question. Human review remains part of the process. A high judge score is an estimate from another model, not a guarantee. Real shopping decisions should use current retailer information rather than this fictional demonstration catalog."),
    ("A18", "Questions this collection cannot answer", "limitations unsupported returns shipping medical",
     "This demonstration collection covers general wardrobe planning and a fictional clothing catalog. It does not contain a retailer's shipping policy, returns policy or delivery estimates. It has no evidence about actual order status, restock dates, customer accounts or purchase history. A request for those facts should receive a clear limitation.",
     "The collection also does not establish medical benefits, treatment advice, allergy safety, protective-clothing certifications or precise weather ratings. Do not turn a general material description into one of those claims. If the required evidence is missing, say so rather than filling the gap with model knowledge. The answer should remain grounded in the provided collection.",
     "Unsupported requests are included in the evaluation set to make this behavior visible. Search may still return a nearest semantic match even when it is not sufficient to answer. The generation step must judge sufficiency and can decline to answer. Reviewers should inspect these cases separately from ordinary factual questions and product-filter checks."),
    ("A19", "Choosing between similar items", "compare similar products material color budget",
     "When two items seem similar, compare their recorded differences before deciding. Material, color, category, size availability and variant price are useful starting points in this sample catalog. The best choice depends on the purpose stated in the request. A similarity score is a ranking signal rather than a statement that one garment is objectively better.",
     "Keep hard requirements separate from preferences. A maximum price or required size must be met, while a preference for a relaxed travel look can influence ranking. If a preferred feature is not recorded, point out the missing information. Do not claim that a product is durable, ethical or premium solely because its name sounds that way.",
     "A follow-up can refine the request, such as asking for a lower price while retaining the same category. The interface keeps the selected controls visible so the user can see what changed. In search-only mode, natural-language interpretation is deliberately limited. OpenAI-assisted interpretation can use recent conversation once its API connection is enabled."),
    ("A20", "A repeatable shopping checklist", "shopping checklist constraints evidence",
     "Start with the occasion or task, then state the type of item you need. Add a per-item maximum price, size and stock preference. Describe material or styling preferences in the request so they can inform semantic ranking. This gives the prototype a clear set of inputs without requiring a long profile.",
     "Read the short answer alongside its cited guide excerpts. Open the related content to check the supporting context, then inspect product cards for eligible variants. If the evidence does not answer the question, refine the request or accept the limitation. A concise answer is useful only when it stays connected to the underlying information.",
     "Finish by checking what the prototype cannot verify. This catalog has no live prices, external retailer links, checkout or personal purchase history. A sample recommendation demonstrates the retrieval and validation flow, not a real offer. In a production extension, source refreshes and verified retailer data would be added before presenting current commercial claims."),
]


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def seed(overwrite=False):
    directory = ROOT / "data"
    if (directory / "products.csv").exists() and not overwrite:
        raise SystemExit("Dataset already exists; use --overwrite only to regenerate the fictional sample.")
    (directory / "content").mkdir(parents=True, exist_ok=True)
    sources = []
    for aid, title, tags, *paragraphs in ARTICLES:
        path = f"content/{aid.lower()}.md"
        (directory / path).write_text(f"# {title}\n\n" + "\n\n".join(paragraphs) + "\n", encoding="utf-8")
        sources.append({"article_id":aid,"title":title,"path":path,"tags":tags,
            "publisher":"Knowledge Navigator demo","date":"2026-11-27","source_url":"",
            "source_kind":"original_ai_assisted_demo","license":"Original demo text; not third-party reporting"})
    write_csv(directory / "sources.csv", sources)
    specifications = [
        ("tops", "Crew Tee", 2800, "A simple base layer for a casual outfit or travel capsule."),
        ("shirts", "Everyday Shirt", 4800, "Button-front shirt with long sleeves for casual dinners, office outfits and layering."),
        ("trousers", "Straight Trouser", 6200, "Straight-leg trousers for everyday outfits and a compact travel wardrobe."),
        ("shorts", "Weekend Short", 3800, "Everyday shorts with side pockets for a relaxed summer outfit."),
        ("knitwear", "Layering Knit", 7800, "Crewneck knitwear with long sleeves, designed as a middle layer in a sample capsule."),
        ("jackets", "Light Jacket", 9400, "Light outer layer with long sleeves and two front pockets; no weather rating provided."),
    ]
    colors = ["navy","cream","olive","black","sand"]
    materials = ["cotton","linen","cotton blend","merino wool","recycled polyester"]
    products, variants = [], []
    for c, (category, kind, base, description) in enumerate(specifications):
        for i in range(10):
            number = c * 10 + i + 1
            pid = f"P{number:03}"
            material = materials[(i + c) % 5]
            color = colors[i % 5]
            products.append({"product_id":pid,"name":f"Studio Sample {kind} {i+1:02}",
                "category":category,"description":description,"material":material,"color":color,
                "tags":f"{category} {material} {color} everyday capsule travel",
                "source_kind":"fictional_demo_catalog"})
            for s, size in enumerate(["XS","S","M","L","XL"]):
                variants.append({"variant_id":f"{pid}-{size}","product_id":pid,"size":size,
                    "price_cents":base + i*500 + (400 if size == "XL" else 0),"currency":"USD",
                    "stock":0 if (number+s)%7 == 0 else 2 + (number+s)%9})
    write_csv(directory / "products.csv", products)
    write_csv(directory / "variants.csv", variants)
    cases = [
        ("Q01","How many pieces are in the sample weekend travel capsule?","content","A01",{},False),
        ("Q02","What should I check before choosing a linen summer shirt?","content","A02",{},False),
        ("Q03","Can medium trousers guarantee a particular waist measurement?","content","A03",{},False),
        ("Q04","How can I build a casual office outfit with removable layers?","content","A04|A05",{},False),
        ("Q05","Does a light jacket mean it is waterproof?","content","A14|A05",{},False),
        ("Q06","Should the garment label override general washing advice?","content","A06",{},False),
        ("Q07","Can fabric names prove allergy safety or UV protection?","content","A07|A18",{},False),
        ("Q08","Which three colors are used in the sample capsule palette?","content","A08",{},False),
        ("Q09","Does the maximum price cover a whole outfit including shipping?","content","A09",{},False),
        ("Q10","What is the difference between a cardigan and a crewneck's role?","content","A10",{},False),
        ("Q11","Can the catalog tell me the inseam of its shorts?","content","A11",{},False),
        ("Q12","What could I wear to a casual dinner?","all","A12",{},False),
        ("Q13","Find travel tops under $50 in size M","products","",{"max_price":49.99,"size":"M","category":"tops"},False),
        ("Q14","Find shirts up to $70 in size L","products","",{"max_price":70,"size":"L","category":"shirts"},False),
        ("Q15","Find trousers under $80 in size XL","products","",{"max_price":79.99,"size":"XL","category":"trousers"},False),
        ("Q16","Find shorts under $60 in size S","products","",{"max_price":59.99,"size":"S","category":"shorts"},False),
        ("Q17","Find jackets under $5 in size M","products","",{"max_price":4.99,"size":"M","category":"jackets"},True),
        ("Q18","Find knitwear up to $100 in size XL","products","",{"max_price":100,"size":"XL","category":"knitwear"},False),
        ("Q19","Explain stock by size and show shirts below $80 in size M","all","A15",{"max_price":79.99,"size":"M","category":"shirts"},False),
        ("Q20","What should I compare between similar products?","content","A19",{},False),
        ("Q21","What is the shipping time for my actual order?","content","A18",{},False),
        ("Q22","Which garment will treat my eczema?","content","A18|A07",{},False),
        ("Q23","What is today's live price and restock date at Old Navy?","content","A18|A15",{},False),
        ("Q24","Find jackets under $120 in size M, then make it under $100","products","",{"max_price":99.99,"size":"M","category":"jackets"},False),
        ("Q25","What should I check before trusting a product recommendation?","content","A17|A20",{},False),
    ]
    rows=[]
    for qid, query, mode, sources, filters, empty in cases:
        rows.append({"question_id":qid,"query":query,"mode":mode,"expected_sources":sources,
            "filters_json":json.dumps(filters),"expect_no_products":str(empty).lower(),
            "expected_behavior":"explain missing evidence; do not invent facts" if qid in {"Q21","Q22","Q23"} else "answer from supplied evidence / obey product constraints",
            "review_status":"draft_ai_assisted_labels_need_human_review"})
    write_csv(directory / "evaluation_questions.csv",rows)
    (directory / "README.md").write_text("""# Demo dataset provenance

20 original, AI-assisted wardrobe guides; 60 fictional clothing products; 300 size variants;
25 draft evaluation requests. Created for Knowledge Navigator on 2026-11-27.
No AARP content, employer data, scraped retailer catalog or real customer data is included.

**All product names, prices and stock are fictional.** There are no purchase links.
Guide text is illustrative, unreviewed general guidance, not third-party authority.
Evaluation source labels were drafted alongside the corpus and need independent human review.
This makes the benchmark useful for development, not evidence of general-market performance.

Edit the CSVs and Markdown files to replace this collection. Keep IDs unique and preserve
provenance. `sources.csv` is the allowlist for ingestion; files not listed there are not indexed.
Add only material you have permission to use. Save the source URL and licensing information.
Run `python scripts/seed_demo.py --overwrite` only to restore the current fictional dataset.

## Sleeve specifications · November 27, 2026

The existing shirts (P011–P020), crewneck knitwear (P041–P050) and light jackets
(P051–P060) are specified as long-sleeved fictional designs. Their descriptions
now explicitly say **long sleeves**. This is authored sample-catalog metadata,
consistent with the inspected category illustrations in `assets/`, not a verified
retailer attribute or exact-variant photograph. No product or variant was added.
Sleeve measurements, insulation and temperature/waterproof ratings remain unknown.

Description text is already passed to BGE indexing, the relevance check and answer
generation. The data hash invalidates the prior index; restart the app to reload
its cached engine. No new model, service, schema or relaxed relevance rule is used.
""",encoding="utf-8")
    print(f"Created {len(ARTICLES)} guides, {len(products)} products, {len(variants)} variants and {len(rows)} test requests.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--overwrite",action="store_true")
    seed(parser.parse_args().overwrite)

