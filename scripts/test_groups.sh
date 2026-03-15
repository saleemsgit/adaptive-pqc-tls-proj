#!/usr/bin/env bash
# Test which hybrid group names are valid

groups=(
  x25519_mlkem512
  x25519_mlkem768
  x25519_mlkem1024
  x448_mlkem768
  p384_mlkem768
  bp384_mlkem768
  X25519MLKEM768
  SecP256r1MLKEM768
  p521_mlkem1024
  bp512_mlkem1024
  SecP384r1MLKEM1024
)

for g in "${groups[@]}"; do
  echo "== $g =="
  openssl s_client -tls1_3 -provider default -provider oqsprovider -groups "$g" -connect 127.0.0.1:1 </dev/null 2>&1 | head -n 3
  echo
done
