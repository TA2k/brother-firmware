# Private firmware inputs

Place your own original `LZ5014_R.djf` here, or pass `--source /path/to/file`
to the builder. Unmodified manufacturer inputs are not committed or attached to
releases. The release workflows download their exact R (J5720DW) or ZA (J5730DW)
input on the runner. The builder accepts only the exact SHA-256 in the supported
profile.

Files in this directory are ignored by Git except this README. Do not include
original firmware, device serial numbers, credentials, or private captures in
source archives or public issues.
