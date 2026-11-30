import Foundation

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

#if canImport(MLX)
import MLX

public enum MLXEngine {
    public static var isAvailable: Bool { true }

    public static func getGPUDeviceInfo() -> MLXGPUDeviceInfo {
        let info = GPU.deviceInfo()
        let mb = 1024.0 * 1024.0
        let totalMem = Int(Double(info.memorySize) / mb)
        let maxWorking = Int(Double(info.maxRecommendedWorkingSetSize) / mb)
        let maxBuf = Int(Double(info.maxBufferSize) / mb)

        return MLXGPUDeviceInfo(
            architecture: info.architecture,
            totalMemoryMB: totalMem,
            maxWorkingSetMB: maxWorking,
            maxBufferMB: maxBuf,
            isMetalSupported: true
        )
    }

    /// Benchmarks Apple Silicon Metal unified memory throughput using MLX tensors
    public static func benchmarkMemoryBandwidth(iterations: Int = 100) -> (bandwidthGBs: Double, durationMs: Double) {
        let size = 10_000_000 // 10M Float32 elements = 40 MB
        let a = MLXArray.ones([size], dtype: .float32)
        let b = MLXArray.ones([size], dtype: .float32)

        let start = DispatchTime.now()
        for _ in 0..<iterations {
            let c = a + b
            eval(c)
        }
        let end = DispatchTime.now()

        let elapsedSeconds = Double(end.uptimeNanoseconds - start.uptimeNanoseconds) / 1_000_000_000.0
        let bytesProcessed = Double(size * 4 * 3 * iterations) // 2 reads + 1 write
        let gbProcessed = bytesProcessed / (1024.0 * 1024.0 * 1024.0)
        let bandwidthGBs = gbProcessed / elapsedSeconds

        return (bandwidthGBs: bandwidthGBs, durationMs: elapsedSeconds * 1000.0)
    }
}
#else
public enum MLXEngine {
    public static var isAvailable: Bool { false }

    public static func getGPUDeviceInfo() -> MLXGPUDeviceInfo {
        return MLXGPUDeviceInfo(
            architecture: "Apple Silicon Metal (llama.cpp engine active)",
            totalMemoryMB: 0,
            maxWorkingSetMB: 0,
            maxBufferMB: 0,
            isMetalSupported: true
        )
    }

    public static func benchmarkMemoryBandwidth(iterations: Int = 100) -> (bandwidthGBs: Double, durationMs: Double) {
        return (bandwidthGBs: 0.0, durationMs: 0.0)
    }
}
#endif

