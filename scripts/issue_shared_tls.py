"""Issue one LAN certificate. Never install trust or replace existing keys."""

import argparse
from pathlib import Path
import re
import secrets
import subprocess
from tempfile import TemporaryDirectory


def issue(host, destination):
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if not re.fullmatch(rf"{label}\.local", host):
        raise SystemExit("Supply the Mac's lowercase .local hostname")
    if destination.exists():
        raise SystemExit("Existing shared TLS files preserved. See docs/SHARED_BANKFLOW_SETUP.md")

    with TemporaryDirectory(dir=destination.parent) as tmp:
        work = Path(tmp)

        def openssl(*args):
            subprocess.run(["openssl", *args], cwd=work, check=True, capture_output=True)

        (work / "config").write_text(
            "[req]\ndistinguished_name=dn\n[dn]\n[issuer]\n"
            "basicConstraints=critical,CA:true,pathlen:0\n"
            "keyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n"
            f"nameConstraints=critical,permitted;DNS:{host},excluded;DNS:.{host}\n"
            "[web]\nbasicConstraints=critical,CA:false\n"
            "keyUsage=critical,digitalSignature,keyEncipherment\n"
            "extendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid\n"
            f"subjectAltName=DNS:{host}\n"
        )
        output = work / "shared"
        web = output / "web"
        web.mkdir(parents=True)
        issuer = output / "BankFlow-LAN.crt"
        req = ("req", "-new", "-newkey", "rsa:2048", "-nodes", "-sha256", "-config", "config")
        openssl(*req, "-x509", "-days", "90", "-extensions", "issuer", "-subj",
                "/CN=BankFlow classroom LAN", "-keyout", "issuer.key", "-out", issuer)
        openssl(*req, "-subj", f"/CN={host}", "-keyout", web / "key.pem", "-out", "req")
        openssl("x509", "-req", "-in", "req", "-sha256", "-days", "89",
                "-CA", issuer, "-CAkey", "issuer.key", "-extfile", "config",
                "-extensions", "web", "-set_serial", str(secrets.randbits(120) + 1),
                "-out", web / "cert.pem")
        openssl("verify", "-purpose", "sslserver", "-CAfile", issuer, web / "cert.pem")
        (web / "key.pem").chmod(0o600)
        output.rename(destination)
        # TemporaryDirectory removes the signing key. Only web/ is mounted.


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host")
    dest = Path(__file__).resolve().parents[1] / ".phase11" / "shared"
    issue(parser.parse_args().host, dest)
    print("Only distribute the public certificate", dest / "BankFlow-LAN.crt")
