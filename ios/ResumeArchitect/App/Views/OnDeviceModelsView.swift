import SwiftUI

public struct OnDeviceModelsView: View {
    @ObservedObject private var manager = ModelDownloadManager.shared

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

                Section(
                    header: Text("On-Device SLM Catalog"),
                    footer: Text("Small Language Models (SLMs) quantized to 4-bit (GGUF) run directly on Apple Silicon without cloud dependencies.")
                ) {
                    ForEach(LocalModelRegistry.availableModels) { model in
                        VStack(alignment: .leading, spacing: 8) {
                            HStack {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(model.name)
                                        .font(.headline)
                                    Text("\(model.parameterSize) • \(model.downloadSize)")
                                        .font(.caption)
                                        .foregroundColor(.secondary)
                                }
                                Spacer()

                                if manager.downloadedModels.contains(model.id) {
                                    HStack(spacing: 4) {
                                        Image(systemName: "checkmark.circle.fill")
                                            .foregroundColor(.green)
                                        Text("Ready")
                                            .font(.caption)
                                            .fontWeight(.bold)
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
}
