import Foundation
#if canImport(Metal)
import Metal
#endif

public struct MLXGPUDeviceInfo: Sendable {
    public var architecture: String
    public var totalMemoryMB: Int
    public var maxWorkingSetMB: Int
    public var maxBufferMB: Int
    public var isMetalSupported: Bool

    public init(
        architecture: String,
        totalMemoryMB: Int,
        maxWorkingSetMB: Int,
        maxBufferMB: Int,
        isMetalSupported: Bool
    ) {
        self.architecture = architecture
        self.totalMemoryMB = totalMemoryMB
        self.maxWorkingSetMB = maxWorkingSetMB
        self.maxBufferMB = maxBufferMB
        self.isMetalSupported = isMetalSupported
    }
}

public enum MLXEngine {
    public static var isAvailable: Bool {
        #if canImport(Metal) && !targetEnvironment(simulator)
        return MTLCreateSystemDefaultDevice() != nil
        #else
        return false
        #endif
    }

    public static func getGPUDeviceInfo() -> MLXGPUDeviceInfo {
        let mb = 1024 * 1024
        let totalPhysicalMB = Int(ProcessInfo.processInfo.physicalMemory / UInt64(mb))

        #if canImport(Metal)
        if let device = MTLCreateSystemDefaultDevice() {
            let maxWorkingMB = Int(device.recommendedMaxWorkingSetSize / UInt64(mb))
            let maxBufMB = Int(device.maxBufferLength / mb)
            #if targetEnvironment(simulator)
            let arch = "\(device.name) (iOS Simulator)"
            let metalActive = false
            #else
            let arch = device.name
            let metalActive = true
            #endif
            return MLXGPUDeviceInfo(
                architecture: arch,
                totalMemoryMB: totalPhysicalMB,
                maxWorkingSetMB: maxWorkingMB,
                maxBufferMB: maxBufMB,
                isMetalSupported: metalActive
            )
        }
        #endif

        return MLXGPUDeviceInfo(
            architecture: "Apple Silicon CPU Fallback",
            totalMemoryMB: totalPhysicalMB,
            maxWorkingSetMB: totalPhysicalMB / 2,
            maxBufferMB: 256,
            isMetalSupported: false
        )
    }

    /// Lightweight non-blocking sanity benchmark replacing heavy MLX tensor allocation
    public static func benchmarkMemoryBandwidth(iterations: Int = 10) -> (bandwidthGBs: Double, durationMs: Double) {
        let count = 1_000_000
        var buffer = [Float](repeating: 1.0, count: count)
        let start = DispatchTime.now()
        for _ in 0..<iterations {
            for idx in stride(from: 0, to: count, by: 64) {
                buffer[idx] += 1.0
            }
        }
        let end = DispatchTime.now()
        let elapsedSeconds = max(0.0001, Double(end.uptimeNanoseconds - start.uptimeNanoseconds) / 1_000_000_000.0)
        let bytesProcessed = Double(count * MemoryLayout<Float>.stride * iterations) / 64.0
        let gbProcessed = bytesProcessed / (1024.0 * 1024.0 * 1024.0)
        return (bandwidthGBs: gbProcessed / elapsedSeconds, durationMs: elapsedSeconds * 1000.0)
    }
}
