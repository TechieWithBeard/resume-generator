import SwiftUI

public struct ProfileEditorView: View {
    @ObservedObject private var profileStore = ProfileStore.shared

    @State private var name: String = ""
    @State private var title: String = ""
    @State private var email: String = ""
    @State private var linkedin: String = ""
    @State private var portfolio: String = ""
    @State private var summary: String = ""
    @State private var skills: [String: [String]] = [:]
    @State private var experiences: [ExperienceItem] = []

    @State private var newSkillCategory: String = ""
    @State private var newSkillInputs: [String: String] = [:]
    @State private var showSavedAlert: Bool = false

    public init() {}

    public var body: some View {
        NavigationStack {
            Form {
                Section(header: Text("Personal Contact Information")) {
                    TextField("Full Name", text: $name)
                    TextField("Verified Primary Title", text: $title)
                    TextField("Email", text: $email)
                        .textInputAutocapitalization(.never)
                        .keyboardType(.emailAddress)
                    TextField("LinkedIn URL", text: $linkedin)
                        .textInputAutocapitalization(.never)
                    TextField("Portfolio URL", text: $portfolio)
                        .textInputAutocapitalization(.never)
                }

                Section(header: Text("Base Executive Summary")) {
                    TextEditor(text: $summary)
                        .frame(minHeight: 110)
                }

                Section(header: Text("Skills Taxonomy (Editable)")) {
                    ForEach(skills.keys.sorted(), id: \.self) { category in
                        VStack(alignment: .leading, spacing: 8) {
                            HStack {
                                Text(HTMLTemplateEngine.formatSkillCategory(category))
                                    .font(.subheadline)
                                    .fontWeight(.bold)
                                Spacer()
                                Button(role: .destructive) {
                                    skills.removeValue(forKey: category)
                                } label: {
                                    Image(systemName: "trash")
                                        .font(.caption)
                                }
                                .buttonStyle(.plain)
                            }

                            let items = skills[category] ?? []
                            FlowSkillsWrapView(items: items) { itemToRemove in
                                var list = skills[category] ?? []
                                list.removeAll { $0 == itemToRemove }
                                skills[category] = list
                            }

                            HStack {
                                TextField("Add skill...", text: Binding(
                                    get: { newSkillInputs[category] ?? "" },
                                    set: { newSkillInputs[category] = $0 }
                                ))
                                .textFieldStyle(.roundedBorder)
                                .font(.caption)

                                Button("Add") {
                                    let val = (newSkillInputs[category] ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
                                    guard !val.isEmpty else { return }
                                    var list = skills[category] ?? []
                                    if !list.contains(where: { $0.caseInsensitiveCompare(val) == .orderedSame }) {
                                        list.append(val)
                                        skills[category] = list
                                    }
                                    newSkillInputs[category] = ""
                                }
                                .buttonStyle(.bordered)
                                .font(.caption)
                            }
                        }
                        .padding(.vertical, 4)
                    }

                    HStack {
                        TextField("New category (e.g. Cloud & DevOps)", text: $newSkillCategory)
                            .textFieldStyle(.roundedBorder)
                            .font(.caption)
                        Button("Add Group") {
                            let cat = newSkillCategory.trimmingCharacters(in: .whitespacesAndNewlines)
                            guard !cat.isEmpty else { return }
                            if skills[cat] == nil {
                                skills[cat] = []
                            }
                            newSkillCategory = ""
                        }
                        .buttonStyle(.borderedProminent)
                        .font(.caption)
                    }
                }

                Section(header: Text("Verified Employment History (\(experiences.count) Roles)")) {
                    ForEach($experiences) { $exp in
                        NavigationLink {
                            ExperienceBulletsEditorView(experience: $exp)
                        } label: {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(exp.role)
                                    .font(.subheadline)
                                    .fontWeight(.bold)
                                Text(exp.company)
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                                Text("\(exp.highlights.count) bullets • Tap to edit & AI rephrase")
                                    .font(.caption2)
                                    .foregroundColor(.blue)
                            }
                            .padding(.vertical, 2)
                        }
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
        self.skills = p.skills
        self.experiences = p.experience
    }

    private func saveChanges() {
        var updated = profileStore.currentProfile
        updated.name = self.name
        updated.title = self.title
        updated.email = self.email
        updated.linkedin = self.linkedin
        updated.portfolio = self.portfolio
        updated.summary = self.summary
        updated.skills = self.skills
        updated.experience = self.experiences
        profileStore.saveProfile(updated)
        showSavedAlert = true
    }

    private func resetToDefault() {
        profileStore.resetToDefault()
        loadCurrent()
    }
}

private struct FlowSkillsWrapView: View {
    var items: [String]
    var onRemove: (String) -> Void

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                ForEach(items, id: \.self) { skill in
                    HStack(spacing: 4) {
                        Text(skill)
                            .font(.caption2)
                            .fontWeight(.medium)
                        Button {
                            onRemove(skill)
                        } label: {
                            Image(systemName: "xmark.circle.fill")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                        }
                        .buttonStyle(.plain)
                    }
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(Color.blue.opacity(0.1))
                    .cornerRadius(8)
                }
            }
        }
    }
}

public struct ExperienceBulletsEditorView: View {
    @Binding var experience: ExperienceItem
    @State private var newBullet: String = ""
    @State private var rephrasingIndex: Int? = nil
    @State private var isRephrasingNew: Bool = false

    public var body: some View {
        Form {
            Section(header: Text("\(experience.role) — \(experience.company)")) {
                ForEach(experience.highlights.indices, id: \.self) { idx in
                    VStack(alignment: .leading, spacing: 6) {
                        TextEditor(text: $experience.highlights[idx])
                            .frame(minHeight: 68)
                            .font(.caption)

                        HStack {
                            Button {
                                rephraseExisting(at: idx)
                            } label: {
                                HStack(spacing: 4) {
                                    if rephrasingIndex == idx {
                                        ProgressView().scaleEffect(0.7)
                                    } else {
                                        Image(systemName: "sparkles")
                                    }
                                    Text("AI Polish")
                                }
                                .font(.caption2)
                                .fontWeight(.semibold)
                            }
                            .buttonStyle(.bordered)
                            .disabled(rephrasingIndex != nil)

                            Spacer()

                            Button(role: .destructive) {
                                experience.highlights.remove(at: idx)
                            } label: {
                                Label("Remove", systemImage: "trash")
                                    .font(.caption2)
                            }
                        }
                    }
                    .padding(.vertical, 4)
                }
            }

            Section(header: Text("Add Another Bullet Point")) {
                TextEditor(text: $newBullet)
                    .frame(minHeight: 72)
                    .font(.caption)

                HStack {
                    Button {
                        rephraseDraft()
                    } label: {
                        HStack(spacing: 4) {
                            if isRephrasingNew {
                                ProgressView().scaleEffect(0.7)
                            } else {
                                Image(systemName: "sparkles")
                            }
                            Text("AI Rephrase Draft")
                        }
                        .font(.caption)
                    }
                    .buttonStyle(.bordered)
                    .disabled(newBullet.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || isRephrasingNew)

                    Spacer()

                    Button("Add Bullet") {
                        let cleaned = newBullet.trimmingCharacters(in: .whitespacesAndNewlines)
                        guard !cleaned.isEmpty else { return }
                        experience.highlights.append(cleaned)
                        newBullet = ""
                    }
                    .buttonStyle(.borderedProminent)
                    .font(.caption)
                    .disabled(newBullet.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
            }
        }
        .navigationTitle("Edit Highlights")
        .navigationBarTitleDisplayMode(.inline)
    }

    private func rephraseExisting(at index: Int) {
        guard experience.highlights.indices.contains(index) else { return }
        let draft = experience.highlights[index]
        let context = "\(experience.role) at \(experience.company)"
        rephrasingIndex = index
        Task {
            let improved = await LocalSLMInference.rephraseBullet(draft, roleContext: context)
            await MainActor.run {
                if experience.highlights.indices.contains(index) {
                    experience.highlights[index] = improved
                }
                rephrasingIndex = nil
            }
        }
    }

    private func rephraseDraft() {
        let draft = newBullet
        let context = "\(experience.role) at \(experience.company)"
        isRephrasingNew = true
        Task {
            let improved = await LocalSLMInference.rephraseBullet(draft, roleContext: context)
            await MainActor.run {
                newBullet = improved
                isRephrasingNew = false
            }
        }
    }
}
