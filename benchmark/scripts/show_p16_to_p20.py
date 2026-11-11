import json

with open("benchmark/results/corpus_6_to_20_summary.json", encoding="utf-8") as f:
    data = json.load(f)

for pid in range(16, 21):
    p = data[str(pid)]
    print(f"\n==================== PAPER {pid}: {p['paper']['title']} ====================")
    print("DOI:", p['paper']['doi'])
    print("Catalysts:", [(c['catalyst_id'], c['catalyst_label'], c['composition_text'], c['framework_text'], c['support_text']) for c in p['catalysts']])
    print("Methods:", [(m['method_id'], m['method_label'], m['functional'], m['basis_set'], m['software_name']) for m in p['methods']])
    print("Reactions:", [(r['reaction_id'], r['reaction_name'], r['feed_description'], r['product_description']) for r in p['reactions']])
    print("Measurements:", [(m['measurement_id'], m['metric_type'], m['target_property_text'], m['value_real'], m['unit'], m['notes']) for m in p['measurements'][:8]])

