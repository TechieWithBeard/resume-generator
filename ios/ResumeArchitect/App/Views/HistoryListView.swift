import SwiftUI

public struct HistoryListView: View {
    @ObservedObject private var historyStore = HistoryStore.shared
    public var onSelectHistory: (GenerationHistoryItem) -> Void

    public init(onSelectHistory: @escaping (GenerationHistoryItem) -> Void) {
        self.onSelectHistory = onSelectHistory
    }

    public var body: some View {
        NavigationStack {
            List {
                if historyStore.items.isEmpty {
                    VStack(spacing: 12) {
                        Image(systemName: "clock.arrow.circlepath")
                            .font(.system(size: 40))
                            .foregroundColor(.secondary)
                        Text("No Generation History")
                            .font(.headline)
                        Text("Resumes and cover letters tailored for target companies will appear here.")
                            .font(.caption)
                            .foregroundColor(.secondary)
                            .multilineTextAlignment(.center)
                    }
                    .frame(maxWidth: .infinity, alignment: .center)
                    .padding(.vertical, 40)
                } else {
                    ForEach(historyStore.items) { item in
                        Button(action: { onSelectHistory(item) }) {
                            VStack(alignment: .leading, spacing: 6) {
                                HStack {
                                    Text(item.company)
                                        .font(.headline)
                                        .foregroundColor(.primary)
                                    Spacer()
                                    HStack(spacing: 4) {
                                        Image(systemName: "checkmark.seal.fill")
                                            .foregroundColor(.green)
                                        Text("\(item.score)%")
                                            .font(.caption)
                                            .fontWeight(.bold)
                                            .foregroundColor(.green)
                                    }
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 3)
                                    .background(Color.green.opacity(0.12))
                                    .cornerRadius(8)
                                }

                                Text(item.role)
                                    .font(.subheadline)
                                    .foregroundColor(.secondary)

                                HStack {
                                    Text(item.documentType.uppercased())
                                        .font(.caption2)
                                        .fontWeight(.bold)
                                        .padding(.horizontal, 6)
                                        .padding(.vertical, 2)
                                        .background(Color.blue.opacity(0.12))
                                        .foregroundColor(.blue)
                                        .cornerRadius(4)

                                    if item.hiringNote != nil {
                                        Text("+ Cover Letter")
                                            .font(.caption2)
                                            .foregroundColor(.secondary)
                                    }

                                    Spacer()
                                    Text(item.timestamp)
                                        .font(.caption2)
                                        .foregroundColor(.secondary)
                                }
                            }
                            .padding(.vertical, 4)
                        }
                    }
                    .onDelete(perform: deleteItems)
                }
            }
            .navigationTitle("Application History")
            .toolbar {
                if !historyStore.items.isEmpty {
                    ToolbarItem(placement: .topBarTrailing) {
                        Button(role: .destructive, action: { historyStore.clearAll() }) {
                            Text("Clear")
                        }
                    }
                }
            }
        }
    }

    private func deleteItems(at offsets: IndexSet) {
        for index in offsets {
            let item = historyStore.items[index]
            historyStore.removeEntry(id: item.id)
        }
    }
}
