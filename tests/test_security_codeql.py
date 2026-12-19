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
    def test_domain_validation_no_redos(self):
        self.assertTrue(sv._valid_domain("example.com"))
        self.assertTrue(sv._valid_domain("ln.example-domain.org"))
        for bad in ("-"*5000, "a."+"-"*5000, "-bad.com", "bad-.com",
                    "example.c", "example.123", "exa mple.com", "localhost"):
            self.assertFalse(sv._valid_domain(bad), bad[:40])
if __name__=="__main__": unittest.main()
