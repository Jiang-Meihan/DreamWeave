"""Focused closure regression tests. Add the original Member 2 folder to PYTHONPATH.
Without parkroute, data and time-window tests still run; route tests are skipped.
"""
import json
from pathlib import Path
from copy import deepcopy
import importlib.util
from uss_park_map import (DATA_DIR, DAY_TYPES, build_map, validate_map, load_wait_profiles,
    build_ride_closure_profile, HistoricalOperations, ShowAwareOperations,
    solve_historical, next_show_visit, get_show_schedule, classify_day)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output'

def run():
    profiles = load_wait_profiles(OUT)
    baseline = deepcopy(profiles)
    closure = build_ride_closure_profile(profiles['weekday'])
    assert closure == json.loads((OUT/'ride_closure.json').read_text(encoding='utf-8'))
    assert profiles == baseline
    assert closure['historicalStatistics'] == baseline['weekday']['historicalStatistics']
    assert len(closure['slots']) == 20
    count = 0
    for old, new in zip(baseline['weekday']['slots'], closure['slots']):
        assert (old['startTime'], old['endTime']) == (new['startTime'], new['endTime'])
        for a,b in zip(old['attractions'],new['attractions']):
            assert a['attractionId'] == b['attractionId']
            if a['attractionId'] == 'transformers':
                assert b['status']=='CLOSED' and b['waitMinutes'] is None and b['reason']=='simulated_ride_closure'
                count += 1
            else:
                assert a == b
    assert count == 20
    print('PASS: 20 closed entries, 260 unchanged entries, base and historical statistics unchanged')
    assert validate_map() == {'nodes':18,'attractions':14,'shows':3,'entrances':1,'directedLinks':289}
    assert build_map() == json.loads((OUT/'park_map.json').read_text(encoding='utf-8'))
    print('PASS: unchanged map schema, 18 nodes and 289 directed edges')
    for d, k in [('2026-12-08','weekday'),('2026-12-12','weekend'),('2026-12-25','public_holiday')]:
        assert classify_day(d)==k and HistoricalOperations(profiles,d).scenario_id==k
    ops = HistoricalOperations(profiles,'2026-12-08',scenario='ride_closure')
    base = HistoricalOperations(profiles,'2026-12-08')
    assert base.at('transformers',600).status=='OPEN'
    assert all(ops.at('transformers', t).status=='CLOSED' for t in range(600,1200))
    assert ops.closed_all_day('transformers')
    assert not ops.open_in_window('transformers',600,1200)
    for t in range(600,1200):
        assert ops.at('revenge_of_the_mummy',t)==base.at('revenge_of_the_mummy',t)
    assert ops.at('revenge_of_the_mummy',1169).status=='OPEN'
    assert ops.at('revenge_of_the_mummy',1170).status=='CLOSED'
    shows = get_show_schedule()
    assert next_show_visit(shows['waterworld'],830)['startMinute']==840
    assert next_show_visit(shows['waterworld'],831)['startMinute']==960
    assert ShowAwareOperations(ops).at('waterworld',830)==ShowAwareOperations(base).at('waterworld',830)
    try:
        HistoricalOperations(profiles,'2026-12-12',scenario='ride_closure')
    except ValueError: pass
    else: raise AssertionError('Closure must use weekday date')
    print('PASS: automatic date classification, closure, 19:30 cutoff and 10-minute show buffer')
    if importlib.util.find_spec('parkroute') is None:
        print('SKIP: route tests; put original Member 2 folder on PYTHONPATH')
        return
    req = dict(startNodeId='entrance_main',entryTime='2026-12-08T10:00:00+08:00',
               timeBudgetMinutes=120, preferredIpIds=[], selectedAttractionIds=['transformers'],
               mustPlayIds=['revenge_of_the_mummy'])
    def solve(request, **kw):
        return solve_historical(request, profiles=profiles, **kw)
    normal = solve(req)
    assert normal['scenarioId']=='weekday' and any('transformers' in r['attractionIds'] for r in normal['routes'])
    res=solve(req,scenario='ride_closure')
    assert res['scenarioId']=='ride_closure' and res['dayType']=='weekday' and res['closedAttractionIds']==['transformers']
    assert res['routes'] and all('transformers' not in r['attractionIds'] for r in res['routes'])
    assert all('revenge_of_the_mummy' in r['attractionIds'] for r in res['routes'])
    assert all(r['strategy']!='LOWEST_CROWD' for r in res['routes'])
    assert {'code':'ATTRACTION_CLOSED','attractionId':'transformers'} in res['warnings']
    print('PASS: optional closed ride skipped; routes:',[(r['strategy'],r['totalMinutes']) for r in res['routes']])
    required=solve({**req,'mustPlayIds':['transformers'],'selectedAttractionIds':[]},scenario='ride_closure')
    assert required['routes']==[] and {'code':'MUST_PLAY_CLOSED','attractionId':'transformers'} in required['warnings']
    assert {'code':'NO_FEASIBLE_ROUTE'} in required['warnings']
    print('PASS: required closed ride gives MUST_PLAY_CLOSED + NO_FEASIBLE_ROUTE')
    selected=solve({**req,'mustPlayIds':[]},scenario='ride_closure')
    assert selected['routes']==[] and {'code':'ATTRACTION_CLOSED','attractionId':'transformers'} in selected['warnings']
    assert {'code':'NO_FEASIBLE_ROUTE'} in selected['warnings']
    print('PASS: selected-only closed ride gives ATTRACTION_CLOSED + NO_FEASIBLE_ROUTE')
    for d,k in [('2026-12-08','weekday'),('2026-12-12','weekend'),('2026-12-25','public_holiday')]:
        result=solve({**req,'entryTime':d+'T10:00:00+08:00','selectedAttractionIds':[]})
        assert result['scenarioId']==k and result['routes']
    assert profiles==baseline
    print('PASS: all three normal calendar scenarios still solve; baseline remains unchanged')

if __name__=='__main__':
    run()
