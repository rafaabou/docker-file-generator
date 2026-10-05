# SWIFT DOCKER GUIDE — ALL IN ONE
# RECON: Package.swift (tools-version + executableTarget) + resolved pins →
# 8080 (Server-starting log) → Environment.get + mapped health → NIO TLS pair? →
# systemLibrary libs? → swift build outside (verify binary path!) → swift test →
# LINUX check (macOS APIs lie!).
# TEMPLATE: VAPOR-DOCKERFILE (amazonlinux2 builder, amazonlinux:2023 runner, binary only).
# IGNORE: .build/, Tests/; KEEP Package files (resolved = pins!) + Sources/.
# VERIFY: 12 steps + Linux-behavior note. ERRORS: tools mismatch, unpinned
# resolved, C-target libs, macOS-only APIs, TLS libs, 8080 confusion, drift.
