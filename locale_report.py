"""List missing fixed client strings or export a JSON fragment for review."""
import argparse
import json
from languages import NAMES, ROOT, read_pack, coverage


def missing(code):
    source=json.loads((ROOT/'dict.json').read_text(encoding='utf-8'))['exact']
    pack=source if code=='zh-CN' else read_pack(code)
    return {key:'' for key in source if not pack.get(key,'').strip()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--missing',choices=list(NAMES)[1:])
    args=parser.parse_args()
    if args.missing:
        print(json.dumps(missing(args.missing),ensure_ascii=False,indent=2))
    else:
        for code,stats in coverage().items():
            print(code,NAMES[code],stats,sep='\t')


if __name__=='__main__':
    main()
