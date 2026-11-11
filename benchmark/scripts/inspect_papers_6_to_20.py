import sqlite3

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
conn.row_factory = sqlite3.Row
cur = conn.cursor()

for p_id in range(6, 21):
    paper = cur.execute("SELECT * FROM Paper WHERE paper_id = ?", (p_id,)).fetchone()
    print(f"\n{'='*80}\nPAPER {p_id}: {paper['title']}")
    print(f"DOI: {paper['doi']} | Year: {paper['publication_year']} | Journal: {paper['journal']}")
    print(f"Topic: {paper['research_topic']}")
    
    # Catalysts
    cats = cur.execute("SELECT catalyst_id, catalyst_label, catalyst_class, framework_text, composition_text, structural_model_text, active_site_summary FROM Catalyst WHERE paper_id = ?", (p_id,)).fetchall()
    print(f"  Catalysts ({len(cats)}):")
    for c in cats:
        print(f"    - ID {c['catalyst_id']}: label='{c['catalyst_label']}', class='{c['catalyst_class']}', framework='{c['framework_text']}', comp='{c['composition_text']}', model='{c['structural_model_text']}'")
        
    # Methods
    methods = cur.execute("SELECT method_id, method_label, method_class, functional, basis_set, software_name FROM Method WHERE paper_id = ?", (p_id,)).fetchall()
    if methods:
        print(f"  Methods ({len(methods)}):")
        for m in methods:
            print(f"    - ID {m['method_id']}: label='{m['method_label']}', class='{m['method_class']}', func='{m['functional']}', basis='{m['basis_set']}', soft='{m['software_name']}'")

    # Reactions
    rxns = cur.execute("SELECT reaction_id, reaction_name, reaction_class, mechanism_name, overall_stoichiometry_text, feed_description, product_description FROM Reaction WHERE paper_id = ?", (p_id,)).fetchall()
    print(f"  Reactions ({len(rxns)}):")
    for r in rxns:
        print(f"    - ID {r['reaction_id']}: name='{r['reaction_name']}', class='{r['reaction_class']}', feed='{r['feed_description']}', prod='{r['product_description']}'")

    # Experiments
    exps = cur.execute("SELECT experiment_id, experiment_name, experiment_type, temperature_K, pressure_kPa, feed_description FROM Experiment WHERE paper_id = ?", (p_id,)).fetchall()
    if exps:
        print(f"  Experiments ({len(exps)}):")
        for e in exps[:5]:
            print(f"    - ID {e['experiment_id']}: name='{e['experiment_name']}', type='{e['experiment_type']}', temp={e['temperature_K']}, press={e['pressure_kPa']}")

    # Measurements
    meas = cur.execute("""
        SELECT m.measurement_id, m.metric_type, m.target_property_text, m.value_real, m.unit, m.temperature_K, m.notes
        FROM Measurement m
        WHERE m.experiment_id IN (SELECT experiment_id FROM Experiment WHERE paper_id = ?)
           OR m.reaction_id IN (SELECT reaction_id FROM Reaction WHERE paper_id = ?)
           OR m.method_id IN (SELECT method_id FROM Method WHERE paper_id = ?)
    """, (p_id, p_id, p_id)).fetchall()
    print(f"  Measurements ({len(meas)}):")
    for m in meas[:10]:
        print(f"    - ID {m['measurement_id']}: prop='{m['target_property_text']}', metric='{m['metric_type']}', val={m['value_real']} {m['unit']}, temp={m['temperature_K']}, notes='{m['notes']}'")
