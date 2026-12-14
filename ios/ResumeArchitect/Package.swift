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
        .binaryTarget(
            name: "llama",
            path: "Frameworks/llama.xcframework"
        ),
        .target(
            name: "ResumeArchitectCore",
            dependencies: [
                .target(name: "llama", condition: .when(platforms: [.iOS, .macOS]))
            ],
            resources: [
                .process("Resources")
            ]
        ),
        .executableTarget(
            name: "ResumeArchitectRunner",
            dependencies: ["ResumeArchitectCore"]
        ),
        .testTarget(
            name: "ResumeArchitectCoreTests",
            dependencies: ["ResumeArchitectCore"]
        )
    ]
)
