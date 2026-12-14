import Foundation
#if canImport(UIKit)
import UIKit
import WebKit
#endif

public enum PDFExportError: LocalizedError, Sendable {
    case failedToCreatePDF(String)

    public var errorDescription: String? {
        switch self {
        case .failedToCreatePDF(let detail):
            return "Unable to render PDF: \(detail)"
        }
    }
}

public enum PDFExporter {
    public static func formattedFileName(name: String, company: String?, isHiringNote: Bool = false) -> String {
        let cleanName = name.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: " ", with: "_")
            .replacingOccurrences(of: "[^a-zA-Z0-9_-]", with: "", options: .regularExpression)

        let safeName = cleanName.isEmpty ? "Candidate" : cleanName
        let suffix = isHiringNote ? "_Cover_Letter" : ""

        if let comp = company?.trimmingCharacters(in: .whitespacesAndNewlines), !comp.isEmpty {
            let cleanComp = comp.replacingOccurrences(of: " ", with: "_")
                .replacingOccurrences(of: "[^a-zA-Z0-9_-]", with: "", options: .regularExpression)
            if !cleanComp.isEmpty {
                return "\(safeName)-\(cleanComp)\(suffix).pdf"
            }
        }
        return "\(safeName)-Resume\(suffix).pdf"
    }

    #if canImport(UIKit)
    @MainActor
    public static func exportHTMLToPDF(html: String, fileName: String) async throws -> URL {
        // Render through offscreen WKWebView so modern CSS Grid/Flexbox layouts export crisply
        do {
            let data = try await renderViaWebView(html: html)
            let tempURL = FileManager.default.temporaryDirectory.appendingPathComponent(fileName)
            try data.write(to: tempURL, options: .atomic)
            return tempURL
        } catch {
            // Safe UIPrintPageRenderer fallback
            return try renderViaPrintFormatter(html: html, fileName: fileName)
        }
    }

    @MainActor
    private static func renderViaWebView(html: String) async throws -> Data {
        let config = WKWebViewConfiguration()
        // US Letter width (612pt) to match desktop print preview layout
        let webView = WKWebView(frame: CGRect(x: 0, y: 0, width: 612, height: 792), configuration: config)

        let delegate = WebViewPDFLoadDelegate()
        webView.navigationDelegate = delegate

        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            delegate.onFinished = { err in
                if let err {
                    continuation.resume(throwing: err)
                } else {
                    continuation.resume(returning: ())
                }
            }
            webView.loadHTMLString(html, baseURL: nil)
        }
        withExtendedLifetime(delegate) {}

        let pdfConfig = WKPDFConfiguration()
        return try await webView.pdf(configuration: pdfConfig)
    }

    @MainActor
    private static func renderViaPrintFormatter(html: String, fileName: String) throws -> URL {
        let printPageRenderer = UIPrintPageRenderer()
        let printFormatter = UIMarkupTextPrintFormatter(markupText: html)
        printPageRenderer.addPrintFormatter(printFormatter, startingAtPageAt: 0)

        let paperRect = CGRect(x: 0, y: 0, width: 612, height: 792)
        let printableRect = CGRect(x: 20, y: 20, width: 572, height: 752)
        printPageRenderer.setValue(NSValue(cgRect: paperRect), forKey: "paperRect")
        printPageRenderer.setValue(NSValue(cgRect: printableRect), forKey: "printableRect")

        let pdfData = NSMutableData()
        UIGraphicsBeginPDFContextToData(pdfData, paperRect, nil)
        let pageCount = max(1, printPageRenderer.numberOfPages)
        printPageRenderer.prepare(forDrawingPages: NSRange(location: 0, length: pageCount))

        let bounds = UIGraphicsGetPDFContextBounds()
        for i in 0..<pageCount {
            UIGraphicsBeginPDFPage()
            printPageRenderer.drawPage(at: i, in: bounds)
        }
        UIGraphicsEndPDFContext()

        guard pdfData.length > 0 else {
            throw PDFExportError.failedToCreatePDF("Generated PDF buffer was empty.")
        }

        let tempURL = FileManager.default.temporaryDirectory.appendingPathComponent(fileName)
        try pdfData.write(to: tempURL, options: .atomic)
        return tempURL
    }
    #endif
}

#if canImport(UIKit)
@MainActor
private final class WebViewPDFLoadDelegate: NSObject, WKNavigationDelegate {
    var onFinished: ((Error?) -> Void)?

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        // Give CSS Grid/layout a brief frame to settle before snapshot
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.08) {
            self.onFinished?(nil)
            self.onFinished = nil
        }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        onFinished?(error)
        onFinished = nil
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        onFinished?(error)
        onFinished = nil
    }
}
#endif
