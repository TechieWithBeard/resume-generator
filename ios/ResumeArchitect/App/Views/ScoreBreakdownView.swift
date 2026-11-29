import SwiftUI

public struct ScoreBreakdownView: View {
    public var report: ResumeScoreReport

    public init(report: ResumeScoreReport) {
        self.report = report
    }

    public var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                // Header Score Card
                VStack(spacing: 8) {
                    ZStack {
                        Circle()
                            .stroke(Color.gray.opacity(0.2), lineWidth: 10)
                            .frame(width: 100, height: 100)

                        Circle()
                            .trim(from: 0, to: CGFloat(report.overallScore) / 100.0)
                            .stroke(
                                report.overallScore >= 80 ? Color.green : Color.orange,
                                style: StrokeStyle(lineWidth: 10, lineCap: .round)
                            )
                            .rotationEffect(.degrees(-90))
                            .frame(width: 100, height: 100)

                        VStack(spacing: 2) {
                            Text("\(report.overallScore)")
                                .font(.system(size: 28, weight: .bold))
                            Text(report.grade)
                                .font(.caption)
                                .fontWeight(.bold)
                                .foregroundColor(report.overallScore >= 80 ? .green : .orange)
                        }
                    }

                    Text("ATS Resume Quality Score")
                        .font(.headline)
                    Text("Benchmarked against enterprise applicant tracking systems")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
                .padding()
                .frame(maxWidth: .infinity)
                .background(Color.appSecondaryBackground)
                .cornerRadius(16)
                .padding(.horizontal)

                // 9 Dimensions Grid/List
                VStack(alignment: .leading, spacing: 14) {
                    Text("9-Dimension ATS Audit")
                        .font(.title3)
                        .fontWeight(.bold)
                        .padding(.horizontal)

                    ForEach(report.dimensionScores.sorted(by: { $0.key < $1.key }), id: \.key) { dim, score in
                        VStack(alignment: .leading, spacing: 6) {
                            HStack {
                                Text(dim)
                                    .fontWeight(.semibold)
                                Spacer()
                                Text("\(score.score)/\(score.maxScore)")
                                    .font(.subheadline)
                                    .fontWeight(.bold)
                                    .foregroundColor(score.score >= (score.maxScore * 8 / 10) ? .green : .orange)
                            }

                            ProgressView(value: Double(score.score), total: Double(score.maxScore))
                                .tint(score.score >= (score.maxScore * 8 / 10) ? .green : .orange)

                            if let finding = score.findings.first {
                                Text(finding)
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                        .padding()
                        .background(Color.appSecondaryBackground)
                        .cornerRadius(12)
                        .padding(.horizontal)
                    }
                }

                // Recommendations
                if !report.keyRecommendations.isEmpty {
                    VStack(alignment: .leading, spacing: 10) {
                        Text("Actionable Recommendations")
                            .font(.title3)
                            .fontWeight(.bold)

                        ForEach(report.keyRecommendations, id: \.self) { rec in
                            HStack(alignment: .top, spacing: 8) {
                                Image(systemName: "sparkle")
                                    .foregroundColor(.blue)
                                    .font(.caption)
                                    .padding(.top, 2)
                                Text(rec)
                                    .font(.subheadline)
                            }
                        }
                    }
                    .padding()
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.blue.opacity(0.08))
                    .cornerRadius(14)
                    .padding(.horizontal)
                }
            }
            .padding(.vertical)
        }
        .navigationTitle("ATS Score Breakdown")
    }
}
