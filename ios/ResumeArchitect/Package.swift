// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "ResumeArchitect",
    platforms: [
        .iOS(.v17),
        .macOS(.v14)
    ],
    products: [
        .library(
            name: "ResumeArchitectCore",
            targets: ["ResumeArchitectCore"]
        ),
        .executable(
            name: "ResumeArchitectRunner",
            targets: ["ResumeArchitectRunner"]
        )
    ],
    targets: [
        .target(
            name: "ResumeArchitectCore",
            resources: [
                .process("Resources")
            ]
        ),
        .executableTarget(
            name: "ResumeArchitectRunner",
            dependencies: ["ResumeArchitectCore"]
        )
    ]
)
