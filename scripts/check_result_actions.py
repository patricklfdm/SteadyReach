"""Verify the primary actions on four isolated, computed field-project editions."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ras_workflow import app_core, common, result_guidance


def verify(fixtures):
    expected = {
        'new_madrid': ('STOP','CHECK_FIELD_CONTROL',['-1.366','28645.04']),
        'pagosa': ('FIELD','VERIFY_OUTLET_INFLUENCE',['5.937','1400']),
        'merced': ('FIELD','VERIFY_FLOW_PATH',['4700','1.93%','70.14%']),
        'midway': ('FIELD','VERIFY_BARREL_INVERTS',['457']),
    }
    if set(fixtures)!=set(expected):
        raise ValueError('Provide one isolated project ID for each of new_madrid, pagosa, merced and midway')
    results={}
    for case,(mode,code,facts) in expected.items():
        model=app_core.model(fixtures[case])
        assessment=result_guidance.collect(model['id'],dict(summary_hash=model['summary']['sha256'],
                                                            include_assessment=True))['assessment']
        brief=assessment['edition_brief']
        first=brief['rows'][:brief['first_row_count']]
        if (brief['operating_action'] not in first or brief['operating_action']['mode']!=mode
                or brief['next_decision']['code']!=code):
            raise ValueError(case+' primary action changed')
        for language in ('en','zh'):
            visible=' '.join(row[language] for row in first)
            if not all(fact in visible for fact in facts):
                raise ValueError(case+' missing visible evidence in '+language)
        if case=='new_madrid':
            scope={row['station']:row['state'] for row in assessment['purpose_decision']['evidence_extent']
                   if row['quantity']=='stage'}
            if scope!={'28645.04':'EXCEEDED','16479.75':'WITHIN'}:
                raise ValueError('Original independent station results must be preserved')
        results[case]=dict(run=brief['run_id'],summary=model['summary'],action=brief['operating_action'],
                           first_rows=first,survey=brief['survey_priorities'])
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixtures',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    common.save(args.output,verify(common.read(args.fixtures)))
