import sys,os
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bitcoin17
def test_100(): f=bitcoin17.features(); assert f['total']==100 and f['live']==85 and f['roadmap']==15; assert len({x['id'] for x in f['features']})==100
def test_denom(): assert bitcoin17.denomination('100 sats')['bitcoin_only']; assert not bitcoin17.denomination('10 usd')['bitcoin_only']
def test_scale(): assert bitcoin17.scale_plan(100)['tables_needed']==20
def test_supply(): assert bitcoin17.supply(980501)['max_btc']==21000000
if __name__=='__main__':
 for n,f in list(globals().items()):
  if n.startswith('test_'): f(); print(n,'ok')
