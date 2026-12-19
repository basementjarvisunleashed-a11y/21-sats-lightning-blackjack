import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LNBITS_MOCK","1")
import server as sv
class SsrfGuard(unittest.TestCase):
    def test_blocks_private_and_metadata(self):
        for u in ("http://127.0.0.1/admin","http://169.254.169.254/latest/meta-data/",
                  "http://10.0.0.1/","http://[::1]/","file:///etc/passwd",
                  "https://user:pass@example.com/","http://x.onion/"):
            with self.assertRaises(ValueError, msg=u): sv._assert_public_url(u)
    def test_no_command_execution_in_sovereign(self):
        src=open(os.path.join(os.path.dirname(sv.__file__),"sovereign.py")).read()
        for bad in ("subprocess","os.system","Popen","eval(","exec("):
            self.assertNotIn(bad, src)
    def test_no_sensitive_logging(self):
        src=open(sv.__file__).read()
        self.assertNotIn("{result[:120]}", src)
        self.assertNotIn("publish {relay}", src)
        # Remaining-7 hardening: no variable data in any print sink.
        for bad in ("refunded {refund}", "refunded {n}", "address_string()",
                    "fmt % args", "mock_lnbits={"):
            self.assertNotIn(bad, src)
    def test_operator20_kit(self):
        import operator20 as op
        self.assertTrue(op.check_network("signet")["ok"])
        self.assertFalse(op.check_network("mainnet")["ok"])
        self.assertTrue(op.check_macaroon_perms(["invoices:read"])["ok"])
        self.assertFalse(op.check_macaroon_perms(["admin"])["ok"])
        self.assertTrue(op.kill_switch(False, True)["locked"])
        self.assertTrue(op.reconcile(21000, 21000)["ok"])
        self.assertFalse(op.reconcile(1, 2)["ok"])
        drill = op.simulated_drill()
        self.assertFalse(drill["live_signet_run_claimed"])
        self.assertEqual(len(drill["steps"]), 8)
    def test_domain_validation_no_redos(self):
        self.assertTrue(sv._valid_domain("example.com"))
        self.assertTrue(sv._valid_domain("ln.example-domain.org"))
        for bad in ("-"*5000, "a."+"-"*5000, "-bad.com", "bad-.com",
                    "example.c", "example.123", "exa mple.com", "localhost"):
            self.assertFalse(sv._valid_domain(bad), bad[:40])

    def test_actual_live_7_dom_storage_tls_redos(self):
        root=os.path.dirname(sv.__file__)
        server_src=open(sv.__file__).read()
        # TLS: verified only, pinned LND cert supported
        self.assertNotIn("_create_unverified_context", server_src)
        self.assertNotIn("CERT_NONE", server_src)
        self.assertIn("ssl.create_default_context", server_src)
        self.assertIn("LND_TLS_CERT", server_src)
        for page in ("index.html","lobby.html"):
            html=open(os.path.join(root,page)).read()
            # clear-text storage: tokens never persisted in web storage
            self.assertNotIn("localStorage.setItem('hgx_guest_token'", html)
            self.assertNotIn("localStorage.setItem('hgx_session_token'", html)
            self.assertNotIn("localStorage.getItem('hgx_guest_token'", html)
            self.assertNotIn("localStorage.getItem('hgx_session_token'", html)
            # DOM: no textContent reinterpreted as HTML
            for line in html.splitlines():
                if "innerHTML" in line and "textContent" in line:
                    self.assertNotIn("pname", line)
            self.assertIn("escHtml(r.player)", html) if page=="lobby.html" else None
        self.assertIn("escHtml(seat.player)", open(os.path.join(root,"index.html")).read())
        # HttpOnly cookie auth present
        self.assertIn("HttpOnly; SameSite=Lax", server_src)
        self.assertIn('queue_auth_cookies', server_src)
        # ReDoS: evil inputs to former regex parsers return fast/false
        import time, sovereign, bitcoin17
        t0=time.time()
        for bad in ("a"*100000, "a."*50000, "["+"1:"*50000):
            try: sv._validate_endpoint(bad)
            except ValueError: pass
        self.assertFalse(bitcoin17.denomination("cascade decade europe")["flagged"])
        self.assertIn("usd", bitcoin17.denomination("10 USD dollars")["flagged"])
        self.assertFalse(sovereign.invoice("lnbc"+"9"*5000+"1qqqqqq")["valid"])
        self.assertLess(time.time()-t0, 2.0)
if __name__=="__main__": unittest.main()
