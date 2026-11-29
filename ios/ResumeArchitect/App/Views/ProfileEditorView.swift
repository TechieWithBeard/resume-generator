import SwiftUI

public struct ProfileEditorView: View {
    @ObservedObject private var profileStore = ProfileStore.shared

    @State private var name: String = ""
    @State private var title: String = ""
    @State private var email: String = ""
    @State private var linkedin: String = ""
    @State private var portfolio: String = ""
    @State private var summary: String = ""
    @State private var showSavedAlert: Bool = false

    public init() {}

    public var body: some View {
        NavigationStack {
            Form {
                Section(header: Text("Personal Contact Information")) {
                    TextField("Full Name", text: $name)
                    TextField("Primary Title", text: $title)
                    TextField("Email", text: $email)
                        .textInputAutocapitalization(.never)
                    TextField("LinkedIn URL", text: $linkedin)
                        .textInputAutocapitalization(.never)
                    TextField("Portfolio URL", text: $portfolio)
                        .textInputAutocapitalization(.never)
                }

                Section(header: Text("Base Executive Summary")) {
                    TextEditor(text: $summary)
                        .frame(minHeight: 120)
                }

                Section(header: Text("Verified Employment History (\(profileStore.currentProfile.experience.count) Companies)")) {
                    ForEach(profileStore.currentProfile.experience) { exp in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(exp.role)
                                .font(.subheadline)
                                .fontWeight(.bold)
                            Text(exp.company)
                                .font(.caption)
                                .foregroundColor(.secondary)
                            Text("\(exp.highlights.count) verified accomplishment highlights")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                        }
                        .padding(.vertical, 2)
                    }
                }

                Section {
                    Button(action: saveChanges) {
                        HStack {
                            Spacer()
                            Text("Save Profile Changes")
                                .fontWeight(.bold)
                            Spacer()
                        }
                    }

                    Button(role: .destructive, action: resetToDefault) {
                        HStack {
                            Spacer()
                            Text("Reset to Verified Ground Truth")
                            Spacer()
                        }
                    }
                }
            }
            .navigationTitle("Base Profile")
            .onAppear(perform: loadCurrent)
            .alert("Profile Saved", isPresented: $showSavedAlert) {
                Button("OK", role: .cancel) {}
            } message: {
                Text("Your ground truth resume profile has been updated on-device.")
            }
        }
    }

    private func loadCurrent() {
        let p = profileStore.currentProfile
        self.name = p.name
        self.title = p.title
        self.email = p.email ?? ""
        self.linkedin = p.linkedin ?? ""
        self.portfolio = p.portfolio ?? ""
        self.summary = p.summary
    }

    private func saveChanges() {
        var updated = profileStore.currentProfile
        updated.name = self.name
        updated.title = self.title
        updated.email = self.email
        updated.linkedin = self.linkedin
        updated.portfolio = self.portfolio
        updated.summary = self.summary
        profileStore.saveProfile(updated)
        showSavedAlert = true
    }

    private func resetToDefault() {
        profileStore.resetToDefault()
        loadCurrent()
    }
}
