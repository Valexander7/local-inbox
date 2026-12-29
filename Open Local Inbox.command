#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x build/LocalInbox ] || [ desktop/LocalInbox.swift -nt build/LocalInbox ]; then
    make desktop
fi
exec ./linbox desktop
