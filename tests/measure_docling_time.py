import time
from pathlib import Path
from docling.document_converter import DocumentConverter

def measure_docling():
    converter = DocumentConverter()
    
    # AutoSchema (10 pages)
    t0 = time.time()
    res1 = converter.convert("AutoSchema.pdf")
    t1 = time.time() - t0
    print(f"Docling AutoSchema (10 pages): time={t1:.2f}s")
    
    # Schema-Miner Pro (26 pages)
    t0 = time.time()
    res2 = converter.convert("schema-miner-pro- Agentic AI for Ontology Grounding Over LLM-Discovered Scientific Schemas in a Human-in-the-Loop Workflow.pdf")
    t2 = time.time() - t0
    print(f"Docling Schema-Miner Pro (26 pages): time={t2:.2f}s")

if __name__ == "__main__":
    measure_docling()
