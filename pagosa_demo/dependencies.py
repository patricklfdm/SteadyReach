"""Immediate input owners shown before each operator instruction."""
DIRECT={
 'scope':[], 'sources':['scope'], 'fis':['sources'], 'reach':['scope','sources'], 'terrain':['scope','sources'],
 'trace':['terrain','reach'], 'sections':['trace','terrain'], 'spatial':['sections','terrain'],
 'banks':['spatial','terrain'], 'parameters':['fis','banks'], 'gate':['parameters','banks','terrain','reach'],
 'baseline':['gate'], 'qa':['baseline'], 'repair':['baseline','qa','terrain'], 'revision':['repair','parameters'],
 'repair2':['revision','terrain'], 'revision2':['repair2','parameters'], 'rank':['baseline','revision','revision2'],
 'intervals':['rank','selected','terrain'], 'level1':['intervals','selected','parameters'], 'level2':['intervals','level1','parameters'],
 'decision':['rank','up_low','up_high','down_low','down_high','intervals','level1','level2'],
 'reports':['decision','selected'], 'map_plan':['decision','selected','sources'], 'native_terrain':['map_plan','terrain'],
 'gis_export':['native_terrain','selected','map_plan','sources'], 'mapper':['gis_export','selected','map_plan'],
 'delivery':['mapper','reports','map_plan','decision','selected'], 'maps':['delivery'], 'verify':['delivery','maps','reports','decision','selected']}
for case in ('up_low','up_high','down_low','down_high'):DIRECT[case]=['rank','selected','parameters']

def keys(step,outputs):
    return list(dict.fromkeys(outputs['rank']['recommended'] if k=='selected' else k for k in DIRECT[step]))
