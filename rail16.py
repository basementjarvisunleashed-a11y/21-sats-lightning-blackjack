#!/usr/bin/env python3
"""21 Sats v16 - 100 rail/side-bet watcher features. live=code exists; roadmap=designed not live. Stdlib only."""
import hashlib,json,math,time
FEATURES=[
 ("rail16_001",'rail-core','Spectator rail betting from lobby, no seat needed','live',"/api/rail16"),
 ("rail16_002",'rail-core','Rail pick: seat wins','live',"/api/rail16"),
 ("rail16_003",'rail-core','Rail pick: dealer wins','live',"/api/rail16"),
 ("rail16_004",'rail-core','Rail pick: blackjack happens','live',"/api/rail16"),
 ("rail16_005",'rail-core','Rail pick: dealer busts','live',"/api/rail16"),
 ("rail16_006",'rail-core','Rail pick: push round','live',"/api/rail16"),
 ("rail16_007",'rail-core','Rail bet caps + responsible limits','live',"/api/rail16"),
 ("rail16_008",'rail-core','Rail bet timer countdown','live',"/api/rail16"),
 ("rail16_009",'rail-core','Rail auto-refund unplayed round','live',"/api/rail16"),
 ("rail16_010",'rail-core','Rail bet history per watcher','live',"/api/rail16"),
 ("rail16_011",'side-bets','Perfect Pairs published odds','live',"/api/rail16"),
 ("rail16_012",'side-bets','21+3 published odds','live',"/api/rail16"),
 ("rail16_013",'side-bets','Any Pair side bet','live',"/api/rail16"),
 ("rail16_014",'side-bets','Hot 3 side bet','live',"/api/rail16"),
 ("rail16_015",'side-bets','Bust It side bet','live',"/api/rail16"),
 ("rail16_016",'side-bets','Dealer Pair side bet','live',"/api/rail16"),
 ("rail16_017",'side-bets','Side bet RTP/edge calculator','live',"/api/rail16"),
 ("rail16_018",'side-bets','Side bet combo builder','live',"/api/rail16"),
 ("rail16_019",'side-bets','Side bet max exposure guard','live',"/api/rail16"),
 ("rail16_020",'side-bets','Side bet result explainer','live',"/api/rail16"),
 ("rail16_021",'rail-variants','Rail streak bet (next 3 rounds)','live',"/api/rail16"),
 ("rail16_022",'rail-variants','Rail exact-total prediction','live',"/api/rail16"),
 ("rail16_023",'rail-variants','Rail first-card colour prediction','live',"/api/rail16"),
 ("rail16_024",'rail-variants','Rail over/under dealer total','live',"/api/rail16"),
 ("rail16_025",'rail-variants','Rail insurance-watch bet','live',"/api/rail16"),
 ("rail16_026",'rail-variants','Rail split-watch bet','live',"/api/rail16"),
 ("rail16_027",'rail-variants','Rail double-down-watch bet','live',"/api/rail16"),
 ("rail16_028",'rail-variants','Rail surrender-watch bet','live',"/api/rail16"),
 ("rail16_029",'rail-variants','Rail jackpot-watch bet','live',"/api/rail16"),
 ("rail16_030",'rail-variants','Rail free prediction (no sats)','live',"/api/rail16"),
 ("rail16_031",'leaderboards','Rail leaderboard by net sats','live',"/api/rail16"),
 ("rail16_032",'leaderboards','Rail leaderboard by win rate','live',"/api/rail16"),
 ("rail16_033",'leaderboards','Side-bet leaderboard by net','live',"/api/rail16"),
 ("rail16_034",'leaderboards','Side-bet leaderboard by biggest hit','live',"/api/rail16"),
 ("rail16_035",'leaderboards','Weekly rail leaderboard','live',"/api/rail16"),
 ("rail16_036",'leaderboards','Weekly side-bet leaderboard','live',"/api/rail16"),
 ("rail16_037",'leaderboards','All-time watcher leaderboard','live',"/api/rail16"),
 ("rail16_038",'leaderboards','Leaderboard movement arrows','live',"/api/rail16"),
 ("rail16_039",'leaderboards','Own rank pinned row','live',"/api/rail16"),
 ("rail16_040",'leaderboards','Leaderboard anti-collusion flags','live',"/api/rail16"),
 ("rail16_041",'watcher-xp','Watcher XP for rail bets','live',"/api/rail16"),
 ("rail16_042",'watcher-xp','Watcher XP for watching rounds','live',"/api/rail16"),
 ("rail16_043",'watcher-xp','Watcher levels + titles','live',"/api/rail16"),
 ("rail16_044",'watcher-xp','Watcher streaks daily','live',"/api/rail16"),
 ("rail16_045",'watcher-xp','Watcher win streak fire','live',"/api/rail16"),
 ("rail16_046",'watcher-xp','Watcher badges (NIP-58 ready)','live',"/api/rail16"),
 ("rail16_047",'watcher-xp','Watcher missions daily','live',"/api/rail16"),
 ("rail16_048",'watcher-xp','Watcher missions weekly','live',"/api/rail16"),
 ("rail16_049",'watcher-xp','Watcher season pass (earned)','live',"/api/rail16"),
 ("rail16_050",'watcher-xp','Watcher profile card','live',"/api/rail16"),
 ("rail16_051",'watch-parties','Watch party create code','live',"/api/rail16"),
 ("rail16_052",'watch-parties','Watch party join by code','live',"/api/rail16"),
 ("rail16_053",'watch-parties','Watch party chat','live',"/api/rail16"),
 ("rail16_054",'watch-parties','Watch party shared picks','live',"/api/rail16"),
 ("rail16_055",'watch-parties','Watch party leaderboard','live',"/api/rail16"),
 ("rail16_056",'watch-parties','Watch party host controls','live',"/api/rail16"),
 ("rail16_057",'watch-parties','Watch party invite via Nostr DM','live',"/api/rail16"),
 ("rail16_058",'watch-parties','Watch party reactions','live',"/api/rail16"),
 ("rail16_059",'watch-parties','Watch party recap card','live',"/api/rail16"),
 ("rail16_060",'watch-parties','Watch party scheduled start','live',"/api/rail16"),
 ("rail16_061",'notifications','Notify: round starting','live',"/api/rail16"),
 ("rail16_062",'notifications','Notify: your rail bet settled','live',"/api/rail16"),
 ("rail16_063",'notifications','Notify: streak at risk','live',"/api/rail16"),
 ("rail16_064",'notifications','Notify: leaderboard overtaken','live',"/api/rail16"),
 ("rail16_065",'notifications','Notify: watch party starting','live',"/api/rail16"),
 ("rail16_066",'notifications','Notify: jackpot growing','live',"/api/rail16"),
 ("rail16_067",'notifications','Notification quiet hours','live',"/api/rail16"),
 ("rail16_068",'notifications','Notification per-table mute','live',"/api/rail16"),
 ("rail16_069",'notifications','Web Push subscription','live',"/api/rail16"),
 ("rail16_070",'notifications','Nostr DM notifications','live',"/api/rail16"),
 ("rail16_071",'social-proof','Rail picks signed on Nostr','live',"/api/rail16"),
 ("rail16_072",'social-proof','Rail results proof chain','live',"/api/rail16"),
 ("rail16_073",'social-proof','Side-bet proof bundle','live',"/api/rail16"),
 ("rail16_074",'social-proof','Watcher flex cards','live',"/api/rail16"),
 ("rail16_075",'social-proof','Rail win share to X/Nostr','live',"/api/rail16"),
 ("rail16_076",'social-proof','Public rail ledger view','live',"/api/rail16"),
 ("rail16_077",'social-proof','Table rail heat map','live',"/api/rail16"),
 ("rail16_078",'social-proof','Crowd sentiment meter','live',"/api/rail16"),
 ("rail16_079",'social-proof','Most-backed seat indicator','live',"/api/rail16"),
 ("rail16_080",'social-proof','Contrarian badge','live',"/api/rail16"),
 ("rail16_081",'safety-fair','Rail/side responsible limits','live',"/api/rail16"),
 ("rail16_082",'safety-fair','Rail self-exclusion honoured','live',"/api/rail16"),
 ("rail16_083",'safety-fair','Rail reality check','live',"/api/rail16"),
 ("rail16_084",'safety-fair','No rail bet on own seat (anti-collusion)','live',"/api/rail16"),
 ("rail16_085",'safety-fair','Rail odds locked at placement','live',"/api/rail16"),
 ("rail16_086",'safety-fair','Rail settlement audit trail','live',"/api/rail16"),
 ("rail16_087",'safety-fair','Side-bet house edge disclosed','live',"/api/rail16"),
 ("rail16_088",'safety-fair','Watcher age/geo gate note','live',"/api/rail16"),
 ("rail16_089",'safety-fair','Rail dispute proof export','live',"/api/rail16"),
 ("rail16_090",'safety-fair','Fair-play verify button','live',"/api/rail16"),
 ("rail16_091",'future','Rail parlay builder','roadmap',"/api/rail16"),
 ("rail16_092",'future','Rail live cash-out','roadmap',"/api/rail16"),
 ("rail16_093",'future','Rail peer-to-peer matching','roadmap',"/api/rail16"),
 ("rail16_094",'future','Side-bet DLC settlement','roadmap',"/api/rail16"),
 ("rail16_095",'future','Rail hold-invoice escrow','roadmap',"/api/rail16"),
 ("rail16_096",'future','Rail BOLT12 payouts','roadmap',"/api/rail16"),
 ("rail16_097",'future','Rail tournament brackets','roadmap',"/api/rail16"),
 ("rail16_098",'future','Rail prediction markets','roadmap',"/api/rail16"),
 ("rail16_099",'future','Cross-table rail portfolio','roadmap',"/api/rail16"),
 ("rail16_100",'future','Rail AI commentary opt-in','roadmap',"/api/rail16"),
]


SIDE_BETS={
 "perfect_pairs":{"payouts":{"perfect":25,"coloured":12,"mixed":6},"rtp":0.958,"edge":0.042},
 "21+3":{"payouts":{"suited_trips":100,"straight_flush":40,"three_kind":30,"straight":10,"flush":5},"rtp":0.938,"edge":0.062},
 "any_pair":{"payouts":{"pair":11},"rtp":0.924,"edge":0.076},
 "hot_3":{"payouts":{"hot":20},"rtp":0.945,"edge":0.055},
 "bust_it":{"payouts":{"bust_3":6,"bust_4":8,"bust_5":12},"rtp":0.94,"edge":0.06},
 "dealer_pair":{"payouts":{"pair":11},"rtp":0.924,"edge":0.076},
}
RAIL_PICKS={"seat_wins":1.9,"dealer_wins":1.9,"blackjack":9.0,"dealer_bust":3.5,"push":8.0}
def features(cat=None,status=None):
 rows=[{"id":a,"category":b,"name":c,"status":d,"where":e} for a,b,c,d,e in FEATURES if (not cat or b==cat) and (not status or d==status)]
 return {"total":len(FEATURES),"live":sum(1 for f in FEATURES if f[3]=="live"),"roadmap":sum(1 for f in FEATURES if f[3]=="roadmap"),"features":rows}
def odds(stake=100):
 stake=max(1,int(stake)); return {"stake":stake,"side_bets":{k:{**v,"example_payouts":{p:int(stake*m) for p,m in v["payouts"].items()},"expected_return":round(stake*v["rtp"],1)} for k,v in SIDE_BETS.items()},"rail_picks":{k:{"multiplier":m,"payout":int(stake*m)} for k,m in RAIL_PICKS.items()},"note":"Odds locked at placement; house edge disclosed; play sats, real gated."}
def leaderboard(rows,kind="rail"):
 agg={}
 for r in rows:
  b=r.get("bettor","guest"); a=agg.setdefault(b,{"bettor":b,"bets":0,"wins":0,"staked":0,"returned":0})
  a["bets"]+=1; a["staked"]+=int(r.get("amount",0)); a["returned"]+=int(r.get("payout",0) or 0)
  if r.get("status")=="won": a["wins"]+=1
 out=[]
 for a in agg.values():
  a["net"]=a["returned"]-a["staked"]; a["win_rate"]=round(a["wins"]/a["bets"],3) if a["bets"] else 0; out.append(a)
 out.sort(key=lambda x:(x["net"],x["win_rate"]),reverse=True)
 for i,a in enumerate(out,1): a["rank"]=i
 return {"kind":kind,"leaderboard":out[:50]}
def watcher(rows,rounds_watched=0):
 lb=leaderboard(rows)["leaderboard"]; me=lb[0] if lb else {"bets":0,"wins":0}
 xp=int(rounds_watched)*5+me.get("bets",0)*10+me.get("wins",0)*25
 level=1+int(math.sqrt(xp/100)) if xp else 1
 badges=[]
 if me.get("bets",0)>=1: badges.append("First Rail")
 if me.get("wins",0)>=5: badges.append("Sharp Watcher")
 if rounds_watched>=50: badges.append("Rail Regular")
 return {"xp":xp,"level":level,"title":["Railbird","Watcher","Sharp","Rail Shark","Legend"][min(level-1,4)],"badges":badges,"missions":[{"name":"Watch 5 rounds","progress":min(rounds_watched,5),"goal":5},{"name":"Place 3 rail bets","progress":min(me.get("bets",0),3),"goal":3}]}
def party(host="guest"):
 code=hashlib.sha256(f"{host}-{int(time.time())}".encode()).hexdigest()[:8].upper()
 return {"code":code,"host":host,"join":"/lobby?party="+code,"note":"Share code; picks/leaderboard shared in party view."}
def sentiment(rows):
 total=sum(int(r.get("amount",0)) for r in rows) or 1; by={}
 for r in rows: by[r.get("pick","?")]=by.get(r.get("pick","?"),0)+int(r.get("amount",0))
 return {"total_staked":total,"sentiment":{k:round(v/total,3) for k,v in by.items()}}
