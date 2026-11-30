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
    dependencies: [
        .package(url: "https://github.com/ml-explore/mlx-swift", from: "0.21.0"),
    ],
    targets: [
        .binaryTarget(
            name: "llama",
            path: "Frameworks/llama.xcframework"
        ),
        .target(
            name: "ResumeArchitectCore",
            dependencies: [
                "llama",
                .product(name: "MLX", package: "mlx-swift"),
                .product(name: "MLXNN", package: "mlx-swift"),
            ],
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
