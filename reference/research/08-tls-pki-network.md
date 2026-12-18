# Research: TLS, PKI, proxies, and Linux

**Date:** 08.12.2026
**Projects:** 07 (Gate), 03/06 (partially)
**Status:** draft

## Questions

1. How does TLS 1.2 differ from 1.3 and what matters for the handshake?
2. How to verify certificates and revocation in Go?
3. Which fields of `tls.Config`/`x509.VerifyOptions` are required?
4. Which settings of `http.Transport`/`ReverseProxy` matter?
5. What are the requirements of eBPF and what should actually be checked?

## Facts

- TLS 1.3: 1-RTT handshake, forward secrecy by default, fewer cipher suites; 0-RTT speeds up
  reconnection, but allows replay — not for non-idempotent requests.
  Source: [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html).
- TLS 1.2: explicit choice of cipher suites/curves; still needed for older clients.
- Chain: leaf → intermediate → root; the server sends leaf+intermediate, the root lives in the client's trust store.
  SAN is the required identity; CN is deprecated. Source: [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280).
- Revocation: CRL/OCSP; the TLS handshake itself does not guarantee revocation checking. In Go you need
  `VerifyConnection`/`VerifyPeerCertificate` + `x509.ParseRevocationList` or short-lived certificates.
  Source: [crypto/x509](https://pkg.go.dev/crypto/x509).
- `x509.VerifyOptions`: `DNSName`, `Intermediates`, `Roots`, `CurrentTime`, `KeyUsages`, `MaxConstraintComparisions`.
  Source: [x509.VerifyOptions](https://pkg.go.dev/crypto/x509#VerifyOptions).
- `tls.Config`: `MinVersion`, `MaxVersion`, `CipherSuites`, `CurvePreferences`, `NextProtos`,
  `GetCertificate`, `GetConfigForClient`, `VerifyConnection`, `VerifyPeerCertificate`, `ClientAuth`,
  `ClientCAs`, `RootCAs`, `SessionTicketsDisabled`, `KeyLogWriter`.
  Source: [crypto/tls](https://pkg.go.dev/crypto/tls#Config).
- PKI: path length constraints, name constraints, key usage/extended key usage, policy constraints;
  CSR; ACME/cert-manager/step-ca; SPIFFE/SPIRE for workload identity; HSM/KMS for keys.
- `http.Transport` defaults: `MaxIdleConnsPerHost=2`, `IdleConnTimeout=90s`, `TLSHandshakeTimeout=10s`,
  `ExpectContinueTimeout=1s`; under load, increase `MaxIdleConnsPerHost` and set `ResponseHeaderTimeout`.
  Source: [net/http Transport](https://pkg.go.dev/net/http#Transport).
- `ReverseProxy`: `Rewrite` (Go 1.20+), `SetURL`, `SetXForwarded`, `FlushInterval`, `ErrorHandler`,
  `ModifyResponse`, `Transport`; do not trust the client's `X-Forwarded-For`.
  Source: [httputil.ReverseProxy](https://pkg.go.dev/net/http/httputil#ReverseProxy).
- HTTP/2: `MaxConcurrentStreams`, `InitialWindowSize`, keepalive, `GOAWAY`; for a proxy,
  `ForceAttemptHTTP2`, `TLSClientConfig`, `http2.Transport` matter.
- Linux: `ss`, `tcpdump`, `strace`, `lsof`, `ulimit`, `sysctl net.core.somaxconn`, `conntrack`,
  `TIME_WAIT`, ephemeral ports; `SO_REUSEPORT`/systemd socket activation for zero-downtime.
- eBPF: the `cilium/ebpf` README says >=4.4 should work; CO-RE requires BTF (usually 5.2+);
  `CAP_BPF`/root privileges; `bpf2go`, maps, ringbuf, verifier.
  Source: [cilium/ebpf](https://github.com/cilium/ebpf).

## Mental models

- **TLS is channel authentication, not user authorization.** mTLS says "who", RBAC says "what is allowed".
- **A certificate is identity + key + signature.** Check SAN, chain, validity, usage.
- **Revocation is a separate mechanism.** The handshake is not required to hit OCSP/CRL.
- **A proxy is timeouts and limits.** Without them, an upstream hangs the gateway.

## Implications for 07

- Add TLS 1.2 vs 1.3, 0-RTT replay, CT/OCSP stapling/ECH.
- Add `x509.VerifyOptions` and `tls.Config` fields.
- Add PKI constraints, SPIFFE/SPIRE, HSM.
- Add `http.Transport` defaults, `ReverseProxy` fields, request smuggling.
- Fix eBPF: >=4.4, CO-RE/BTF 5.2+, not "4.19+ for kprobe".
- Add `SO_REUSEPORT`/systemd, Linux tools.

## Misconceptions

- "The TLS handshake checks revocation." No.
- "CN is enough." No, SAN is needed.
- "0-RTT is safe for payments." No, replay.
- "mTLS = authorization." No, authentication only.
- "eBPF works on any kernel." No, capabilities/BTF are required.

## Sources

- [RFC 8446: TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 5280: X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280)
- [crypto/tls](https://pkg.go.dev/crypto/tls)
- [crypto/x509](https://pkg.go.dev/crypto/x509)
- [net/http Transport](https://pkg.go.dev/net/http#Transport)
- [httputil.ReverseProxy](https://pkg.go.dev/net/http/httputil#ReverseProxy)
- [cilium/ebpf](https://github.com/cilium/ebpf)
