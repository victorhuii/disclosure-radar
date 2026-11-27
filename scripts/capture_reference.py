"""Save at most five attributed holdings per filer; never full tables or quotes."""
import json
from pathlib import Path
from radar.providers import Sources

ROOT=Path(__file__).resolve().parents[1]

def main():
    sources=Sources();snapshots=[]
    for manager in json.loads((ROOT/'data/managers.json').read_text()):
        snapshot=sources.reference(manager)
        assert len(snapshot['holdings'])<=5
        snapshots.append(snapshot)
        print(manager['name'],snapshot['period_end'],len(snapshot['holdings']),'reference positions')
    target=ROOT/'data/reference-excerpts.json'
    target.write_text(json.dumps(snapshots,indent=2,allow_nan=False))
    print(target)

if __name__=='__main__':main()
