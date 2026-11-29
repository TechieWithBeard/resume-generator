import SwiftUI

public struct OnDeviceModelsView: View {
    @ObservedObject private var manager = ModelDownloadManager.shared
    @State private var isTestingInference: Bool = false
    @State private var testInferenceResult: String = ""
    @State private var testInferenceStatus: String = ""

    public init() {}

    public var body: some View {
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
                        Text("Available System Memory:")
                        Spacer()
                        Text("~\(manager.getAvailableDeviceMemoryMB()) MB")
                            .font(.subheadline)
                            .fontWeight(.bold)
                    }

                    HStack {
                        Image(systemName: "bolt.fill")
                            .foregroundColor(.yellow)
                        Text("Hardware Acceleration:")
                        Spacer()
                        Text("Apple Metal GPU")
                            .font(.subheadline)
                            .fontWeight(.bold)
                    }
                }

                Section(header: Text("On-Device AI Playground")) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Test on-device neural synthesis directly on your iPhone:")
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Button(action: runTestInference) {
                            HStack {
                                Spacer()
                                if isTestingInference {
                                    ProgressView()
                                        .progressViewStyle(CircularProgressViewStyle(tint: .white))
                                        .padding(.trailing, 4)
                                    Text("Synthesizing on Metal GPU...")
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
                    footer: Text("Small Language Models (SLMs) quantized to 4-bit (GGUF) run directly on Apple Silicon without cloud dependencies.")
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

        let activeName = LocalModelRegistry.availableModels.first(where: { $0.id == manager.activeModelId })?.name ?? "Llama 3.2 1B Instruct"

        Task {
            let dummyResume = ProfileStore.shared.currentProfile
            let (summary, status) = await LocalSLMInference.synthesize(
                modelName: activeName,
                base: dummyResume,
                targetRole: "Staff Software Engineer",
                company: "Thermo Fisher Scientific",
                keywords: ["TypeScript", "Angular", "React", "eCharts", "Architecture", "Microfrontends"]
            )

            await MainActor.run {
                self.testInferenceResult = summary
                self.testInferenceStatus = status
                self.isTestingInference = false
            }
        }
    }
}
