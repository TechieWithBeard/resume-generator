import SwiftUI

public struct OnDeviceModelsView: View {
    @ObservedObject private var manager = ModelDownloadManager.shared
    @State private var isTestingInference: Bool = false
    @State private var testInferenceResult: String = ""
    @State private var testInferenceStatus: String = ""

    public init() {}

    public var body: some View {
        let gpuInfo = MLXEngine.getGPUDeviceInfo()

        NavigationStack {
            List {
                Section(header: Text("Device Hardware & Privacy")) {
                    HStack {
                        Image(systemName: "shield.fill")
                            .foregroundColor(.green)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("100% Offline & Private")
                                .font(.subheadline)
                                .fontWeight(.semibold)
                            Text("Resume data and AI inference never leave your iPhone.")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                    .padding(.vertical, 4)

                    HStack {
                        Image(systemName: "memorychip")
                            .foregroundColor(.blue)
                        Text("Safe App Memory Headroom:")
                        Spacer()
                        Text("~\(manager.getAvailableDeviceMemoryMB()) MB")
                            .font(.subheadline)
                            .fontWeight(.bold)
                    }

                    HStack {
                        Image(systemName: "bolt.fill")
                            .foregroundColor(.yellow)
                        Text("Compute Backend:")
                        Spacer()
                        Text(gpuInfo.architecture)
                            .font(.caption)
                            .fontWeight(.bold)
                            .multilineTextAlignment(.trailing)
                    }
                }

                Section(header: Text("On-Device AI Playground")) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Run a full off-main-thread pipeline check:")
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Button(action: runTestInference) {
                            HStack {
                                Spacer()
                                if isTestingInference {
                                    ProgressView()
                                        .progressViewStyle(CircularProgressViewStyle(tint: .white))
                                        .padding(.trailing, 4)
                                    Text("Running Pipeline...")
                                } else {
                                    Image(systemName: "sparkles")
                                    Text("Run Test Neural Inference")
                                }
                                Spacer()
                            }
                            .padding(.vertical, 4)
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(.blue)
                        .disabled(isTestingInference)

                        if !testInferenceStatus.isEmpty {
                            HStack(spacing: 4) {
                                Image(systemName: "checkmark.circle.fill")
                                    .foregroundColor(.green)
                                Text(testInferenceStatus)
                                    .font(.caption2)
                                    .fontWeight(.bold)
                                    .foregroundColor(.green)
                            }
                        }

                        if !testInferenceResult.isEmpty {
                            Text(testInferenceResult)
                                .font(.caption)
                                .padding(10)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .background(Color.blue.opacity(0.08))
                                .cornerRadius(8)
                        }
                    }
                    .padding(.vertical, 4)
                }

                Section(
                    header: Text("On-Device SLM Catalog"),
                    footer: Text("Small Language Models quantized to 4-bit (GGUF) run locally on physical iPhone. Low-memory devices automatically fall back to the verified heuristic engine instead of crashing.")
                ) {
                    ForEach(LocalModelRegistry.availableModels) { model in
                        VStack(alignment: .leading, spacing: 8) {
                            HStack {
                                VStack(alignment: .leading, spacing: 2) {
                                    HStack {
                                        Text(model.name)
                                            .font(.headline)
                                        if manager.activeModelId == model.id {
                                            Text("ACTIVE")
                                                .font(.system(size: 9, weight: .bold))
                                                .padding(.horizontal, 6)
                                                .padding(.vertical, 2)
                                                .background(Color.blue)
                                                .foregroundColor(.white)
                                                .cornerRadius(4)
                                        }
                                    }
                                    Text("\(model.parameterSize) • \(model.downloadSize)")
                                        .font(.caption)
                                        .foregroundColor(.secondary)
                                }
                                Spacer()

                                if manager.downloadedModels.contains(model.id) {
                                    HStack(spacing: 6) {
                                        if manager.activeModelId != model.id {
                                            Button("Set Active") {
                                                manager.activeModelId = model.id
                                            }
                                            .buttonStyle(.bordered)
                                            .font(.caption)
                                        }

                                        Image(systemName: "checkmark.circle.fill")
                                            .foregroundColor(.green)
                                    }
                                } else if manager.isDownloading[model.id] == true {
                                    Button("Cancel", role: .destructive) {
                                        manager.cancelDownload(model: model)
                                    }
                                    .buttonStyle(.bordered)
                                    .font(.caption)
                                } else {
                                    Button("Download") {
                                        manager.startDownload(model: model)
                                    }
                                    .buttonStyle(.borderedProminent)
                                    .font(.caption)
                                }
                            }

                            if manager.isDownloading[model.id] == true {
                                let progress = manager.downloadProgress[model.id] ?? 0.0
                                VStack(alignment: .leading, spacing: 4) {
                                    ProgressView(value: progress)
                                        .tint(.blue)
                                    Text("Downloading: \(Int(progress * 100))%")
                                        .font(.caption2)
                                        .foregroundColor(.secondary)
                                }
                            }

                            if let err = manager.downloadErrors[model.id] {
                                Text(err)
                                    .font(.caption2)
                                    .foregroundColor(.red)
                            }

                            Text(model.recommendedFor)
                                .font(.caption)
                                .foregroundColor(.secondary)

                            HStack {
                                Text("RAM Footprint: \(model.memoryRequiredRAM)")
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                                Spacer()
                                if manager.downloadedModels.contains(model.id) {
                                    Button(role: .destructive, action: { manager.deleteModel(model: model) }) {
                                        Label("Delete", systemImage: "trash")
                                            .font(.caption2)
                                    }
                                }
                            }
                        }
                        .padding(.vertical, 6)
                    }
                }
            }
            .navigationTitle("On-Device AI Models")
        }
    }

    private func runTestInference() {
        self.isTestingInference = true
        self.testInferenceStatus = ""
        self.testInferenceResult = ""

        let dummyResume = ProfileStore.shared.currentProfile
        Task.detached(priority: .userInitiated) {
            let (aligned, audit, _, milestones) = await LocalSLMInference.runAlignmentPipeline(
                base: dummyResume,
                targetRole: "Lead UI Engineer",
                company: "Thermo Fisher Scientific",
                keywords: ["TypeScript", "Angular", "React", "Highcharts", "Architecture"],
                documentType: "resume",
                strictOnePage: false
            )

            await MainActor.run {
                self.testInferenceResult = aligned.summary
                let lastTitle = milestones.last?.title ?? "Alignment Complete"
                self.testInferenceStatus = "\(lastTitle) (Matched: \(audit.directMatches.prefix(4).joined(separator: ", ")))"
                self.isTestingInference = false
            }
        }
    }
}
