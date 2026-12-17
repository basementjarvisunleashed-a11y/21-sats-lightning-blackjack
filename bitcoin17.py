#!/usr/bin/env python3
"""21 Sats v17 - 100 Bitcoin-only features. live=code/policy exists; roadmap=designed not live."""
import hashlib
FEATURES=[
 ("btc17_001",'bitcoin-only','Sats-only denomination everywhere','live',"/api/bitcoin17"),
 ("btc17_002",'bitcoin-only','No fiat balances or pricing','live',"/api/bitcoin17"),
 ("btc17_003",'bitcoin-only','No altcoin deposits','live',"/api/bitcoin17"),
 ("btc17_004",'bitcoin-only','No stablecoin rails','live',"/api/bitcoin17"),
 ("btc17_005",'bitcoin-only','Play sats clearly separated from real sats','live',"/api/bitcoin17"),
 ("btc17_006",'bitcoin-only','21,000 free play sats welcome','live',"/api/bitcoin17"),
 ("btc17_007",'bitcoin-only','Bet limits denominated in sats','live',"/api/bitcoin17"),
 ("btc17_008",'bitcoin-only','Jackpot denominated in sats','live',"/api/bitcoin17"),
 ("btc17_009",'bitcoin-only','Tips in sats','live',"/api/bitcoin17"),
 ("btc17_010",'bitcoin-only','Donations to development in sats','live',"/api/bitcoin17"),
 ("btc17_011",'node','Dealer runs own Bitcoin Core','live',"/api/bitcoin17"),
 ("btc17_012",'node','Core sync gate for real sats','live',"/api/bitcoin17"),
 ("btc17_013",'node','Block-height named games','live',"/api/bitcoin17"),
 ("btc17_014",'node','Mempool tip in proof','live',"/api/bitcoin17"),
 ("btc17_015",'node','Own mempool explorer link','live',"/api/bitcoin17"),
 ("btc17_016",'node','Tor-only Core peering option','live',"/api/bitcoin17"),
 ("btc17_017",'node','Pruned-node operator path','live',"/api/bitcoin17"),
 ("btc17_018",'node','Full-node verification of deposits','live',"/api/bitcoin17"),
 ("btc17_019",'node','Node health in operator score','live',"/api/bitcoin17"),
 ("btc17_020",'node','One-command node stack routine','live',"/api/bitcoin17"),
 ("btc17_021",'lightning-scale','Dealer runs own LND','live',"/api/bitcoin17"),
 ("btc17_022",'lightning-scale','Lightning deposit invoices','live',"/api/bitcoin17"),
 ("btc17_023",'lightning-scale','Lightning withdrawals never gated','live',"/api/bitcoin17"),
 ("btc17_024",'lightning-scale','Channel planner reserve/min/fee','live',"/api/bitcoin17"),
 ("btc17_025",'lightning-scale','Inbound liquidity planner','live',"/api/bitcoin17"),
 ("btc17_026",'lightning-scale','Watchtower client guidance','live',"/api/bitcoin17"),
 ("btc17_027",'lightning-scale','Watchtower server guidance','live',"/api/bitcoin17"),
 ("btc17_028",'lightning-scale','Hold-invoice escrow design','roadmap',"/api/bitcoin17"),
 ("btc17_029",'lightning-scale','BOLT11 invoice parser','live',"/api/bitcoin17"),
 ("btc17_030",'lightning-scale','BOLT12 offers','roadmap',"/api/bitcoin17"),
 ("btc17_031",'custody','Seed never asked or recorded','live',"/api/bitcoin17"),
 ("btc17_032",'custody','Watch-only xpub BTCPay','live',"/api/bitcoin17"),
 ("btc17_033",'custody','Sparrow cold wallet path','live',"/api/bitcoin17"),
 ("btc17_034",'custody','Multisig treasury design','live',"/api/bitcoin17"),
 ("btc17_035",'custody','Timelock CLTV/CSV calculator','live',"/api/bitcoin17"),
 ("btc17_036",'custody','Inheritance timelock design','live',"/api/bitcoin17"),
 ("btc17_037",'custody','PSBT signing flow','roadmap',"/api/bitcoin17"),
 ("btc17_038",'custody','Hardware signer support','roadmap',"/api/bitcoin17"),
 ("btc17_039",'custody','Cashu mint self-host','live',"/api/bitcoin17"),
 ("btc17_040",'custody','Fedimint federation self-host','live',"/api/bitcoin17"),
 ("btc17_041",'verification','Committed shoe SHA-256','live',"/api/bitcoin17"),
 ("btc17_042",'verification','Hash-chained hands','live',"/api/bitcoin17"),
 ("btc17_043",'verification','Hash-chained payments','live',"/api/bitcoin17"),
 ("btc17_044",'verification','Signed settlements on Nostr','live',"/api/bitcoin17"),
 ("btc17_045",'verification','Proof verify endpoint','live',"/api/bitcoin17"),
 ("btc17_046",'verification','Export manifest hashing','live',"/api/bitcoin17"),
 ("btc17_047",'verification','Registry signed heartbeat','live',"/api/bitcoin17"),
 ("btc17_048",'verification','Standings signed snapshots','live',"/api/bitcoin17"),
 ("btc17_049",'verification','Open odds/RTP tables','live',"/api/bitcoin17"),
 ("btc17_050",'verification','Reproducible builds','roadmap',"/api/bitcoin17"),
 ("btc17_051",'open-source-forever','MIT license','live',"/api/bitcoin17"),
 ("btc17_052",'open-source-forever','Public repo from day one','live',"/api/bitcoin17"),
 ("btc17_053",'open-source-forever','Every version accessible','live',"/api/bitcoin17"),
 ("btc17_054",'open-source-forever','Fork-your-own-table rights','live',"/api/bitcoin17"),
 ("btc17_055",'open-source-forever','No proprietary dependencies core','live',"/api/bitcoin17"),
 ("btc17_056",'open-source-forever','Stdlib-only server core','live',"/api/bitcoin17"),
 ("btc17_057",'open-source-forever','Self-host install script','live',"/api/bitcoin17"),
 ("btc17_058",'open-source-forever','Docker image public','live',"/api/bitcoin17"),
 ("btc17_059",'open-source-forever','Release binaries all platforms','live',"/api/bitcoin17"),
 ("btc17_060",'open-source-forever','Signed releases','roadmap',"/api/bitcoin17"),
 ("btc17_061",'no-middleman','No central registry','live',"/api/bitcoin17"),
 ("btc17_062",'no-middleman','Any table runs a registry','live',"/api/bitcoin17"),
 ("btc17_063",'no-middleman','No account required guest play','live',"/api/bitcoin17"),
 ("btc17_064",'no-middleman','Nostr keys as identity','live',"/api/bitcoin17"),
 ("btc17_065",'no-middleman','No KYC for play sats','live',"/api/bitcoin17"),
 ("btc17_066",'no-middleman','Direct Lightning settlement','live',"/api/bitcoin17"),
 ("btc17_067",'no-middleman','Operator is the house','live',"/api/bitcoin17"),
 ("btc17_068",'no-middleman','No platform rake extraction','live',"/api/bitcoin17"),
 ("btc17_069",'no-middleman','Peer table discovery','live',"/api/bitcoin17"),
 ("btc17_070",'no-middleman','Censorship-resistant onion access','live',"/api/bitcoin17"),
 ("btc17_071",'ecosystem','BTCPay Server integration','live',"/api/bitcoin17"),
 ("btc17_072",'ecosystem','LNbits cashier integration','live',"/api/bitcoin17"),
 ("btc17_073",'ecosystem','RTL node management','live',"/api/bitcoin17"),
 ("btc17_074",'ecosystem','Cashu ecash rail','live',"/api/bitcoin17"),
 ("btc17_075",'ecosystem','Fedimint gateway rail','live',"/api/bitcoin17"),
 ("btc17_076",'ecosystem','Nostr relay self-host','live',"/api/bitcoin17"),
 ("btc17_077",'ecosystem','Strfry relay in stack','live',"/api/bitcoin17"),
 ("btc17_078",'ecosystem','Bisq/Sparrow companion docs','live',"/api/bitcoin17"),
 ("btc17_079",'ecosystem','DLC settlement','roadmap',"/api/bitcoin17"),
 ("btc17_080",'ecosystem','Ark protocol rail','roadmap',"/api/bitcoin17"),
 ("btc17_081",'scaling','Stateless spectator rail','live',"/api/bitcoin17"),
 ("btc17_082",'scaling','Registry federation scaling','live',"/api/bitcoin17"),
 ("btc17_083",'scaling','Table sharding by operator','live',"/api/bitcoin17"),
 ("btc17_084",'scaling','Load-test targets published','live',"/api/bitcoin17"),
 ("btc17_085",'scaling','Health/uptime operator score','live',"/api/bitcoin17"),
 ("btc17_086",'scaling','Quality audit score','live',"/api/bitcoin17"),
 ("btc17_087",'scaling','Horizontal operator growth','live',"/api/bitcoin17"),
 ("btc17_088",'scaling','Lightning routing scale path','live',"/api/bitcoin17"),
 ("btc17_089",'scaling','Channel capacity planner','live',"/api/bitcoin17"),
 ("btc17_090",'scaling','Prediction-market scale','roadmap',"/api/bitcoin17"),
 ("btc17_091",'futureproof','Quantum honest roadmap','live',"/api/bitcoin17"),
 ("btc17_092",'futureproof','Address hygiene checker','live',"/api/bitcoin17"),
 ("btc17_093",'futureproof','Silent payments','roadmap',"/api/bitcoin17"),
 ("btc17_094",'futureproof','Miniscript policies','roadmap',"/api/bitcoin17"),
 ("btc17_095",'futureproof','Covenant vaults','roadmap',"/api/bitcoin17"),
 ("btc17_096",'futureproof','BitVM verification','roadmap',"/api/bitcoin17"),
 ("btc17_097",'futureproof','RGB assets refusal policy','live',"/api/bitcoin17"),
 ("btc17_098",'futureproof','Satellite/mesh node path','roadmap',"/api/bitcoin17"),
 ("btc17_099",'futureproof','Post-quantum migration triggers','roadmap',"/api/bitcoin17"),
 ("btc17_100",'futureproof','100-year open-source charter','live',"/api/bitcoin17"),
]

def features(cat=None,status=None):
 f=[{"id":i,"category":c,"name":n,"status":s,"where":w} for i,c,n,s,w in FEATURES if (not cat or c==cat) and (not status or s==status)]
 return {"version":17,"total":len(FEATURES),"live":sum(1 for x in FEATURES if x[3]=="live"),"roadmap":sum(1 for x in FEATURES if x[3]=="roadmap"),"features":f,"thesis":"Only Bitcoin. Self-sovereign. Open source for life. No middleman. All verified. Scales forever as Bitcoin scales."}
def denomination(text=""):
 bad=[w for w in ("usd","eur","cad","fiat","stablecoin","altcoin","$") if w in text.lower()]
 return {"bitcoin_only":not bad,"flagged":bad,"unit":"sats"}
def supply(height=980501):
 era=height//210000; reward=50/(2**era); issued=sum(210000*50/(2**e) for e in range(era))+ (height-era*210000)*reward
 return {"height":height,"era":era,"block_reward_btc":reward,"issued_btc_approx":round(issued,2),"max_btc":21000000,"next_halving_height":(era+1)*210000}
def scale_plan(players=100):
 players=max(1,int(players)); tables=max(1,(players+4)//5)
 return {"players":players,"tables_needed":tables,"operators_needed":tables,"channels_per_operator":3,"note":"Scale by more sovereign operators, not one central server."}
def verify_manifest(files):
 return {"files":{k:hashlib.sha256(str(v).encode()).hexdigest() for k,v in files.items()},"algorithm":"sha256"}
def no_middleman(flags=None):
 flags=flags or {}; keys=["own_core","own_lnd","own_keys","own_table","open_source"]
 return {"score":sum(1 for k in keys if flags.get(k)),"of":len(keys),"checks":{k:bool(flags.get(k)) for k in keys}}
def ecosystem():
 return {"stack":["Bitcoin Core","LND","Tor","BTCPay","LNbits","Cashu","Fedimint","Nostr relay","mempool","Sparrow"],"middleman":"none","license":"MIT"}
