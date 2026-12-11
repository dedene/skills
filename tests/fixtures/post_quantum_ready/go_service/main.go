package main

import "crypto/tls"

var cfg = &tls.Config{CurvePreferences: []tls.CurveID{tls.X25519, tls.CurveP256}}
