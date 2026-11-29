"""Replay source classifications from two unmodified public survey reports."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from pypdf import PdfReader


def pages(path,expected):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=expected:
            raise ValueError('Public source changed; review the edition before replaying '+path.name)
    return [' '.join((page.extract_text() or '').split()) for page in PdfReader(path).pages]


def audit(mercer,wisconsin):
    a=pages(mercer,'39fae37ace79f1ca09bbabc88b21523d433c1fbbf205d58e7c2053c24fe7cb37')
    b=pages(wisconsin,'73c1a46261c72c37ea85a6d9fd2539707762070909b198a22213836b7a094fcd')
    page=a[38]
    meter=re.search(r'measured discharge \(by current meter\) was ([\d.]+) cubic',page)
    tail=re.search(r'measured tailwater elevation \(([\d.]+) ft\)',page)
    geom=re.search(r'CV EX01 10\.,0\.,([\d.]+),([\d.]+),([\d.]+),1',page)
    if not all((meter,tail,geom)) or 'CG 213,30.' not in page:
        raise ValueError('Mercer original records missing')
    overtopped=re.search(r'8\s*UNT\s*Whisky,\s*Middle4\.96\.5(Yes|No)Survived',b[10])
    if (not overtopped or 'culvert invert elevations, and the road profile' not in b[15] or
        'estimated by adjusting' not in b[15] or not re.search(r'8\s*UNT\s*Whisky,\s*Middle\s*319\s*71',b[27])):
        raise ValueError('Recheck the Wisconsin survey method and site-8 road-flow table')
    length,ds,us=map(float,geom.groups())
    return dict(mercer=dict(publication='USGS WRIR 98-4166, printed pp. 32–33',
        flow_cfs=float(meter[1]),flow_method='current meter',tailwater_ft=float(tail[1]),tailwater_role='prescribed boundary',
        length_ft=length,outlet_invert_ft=ds,inlet_invert_ft=us,road_crest_ft=None,stage_uncertainty_ft=None,
        independent_road_discharge_cfs=None),wisconsin_site_8=dict(publication='NRS-GTR-231, printed pp. 12, 24, figures 4 and 6',
        event='2016-07',surveyed_controls=['cross sections','inverts','road profile'],field_evidence='high-water marks',
        road_overtopped=overtopped[1]=='Yes',
        road_flow_cfs=319,road_share_percent=71,road_flow_method='reconstructed using flood marks',
        independent_road_discharge_cfs=None,shape='pipe arch',supported_native_shape=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mercer',required=True,type=Path)
    parser.add_argument('--wisconsin',required=True,type=Path)
    args=parser.parse_args()
    print(json.dumps(audit(args.mercer,args.wisconsin),indent=2))
