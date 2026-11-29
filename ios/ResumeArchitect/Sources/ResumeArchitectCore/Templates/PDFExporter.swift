import Foundation
#if canImport(UIKit)
import UIKit
import WebKit
#endif

public enum PDFExporter {
    public static func formattedFileName(name: String, company: String?, isHiringNote: Bool = false) -> String {
        let cleanName = name.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: " ", with: "_")
            .replacingOccurrences(of: "[^a-zA-Z0-9_-]", with: "", options: .regularExpression)

        let suffix = isHiringNote ? "_Cover_Letter" : ""

        if let comp = company?.trimmingCharacters(in: .whitespacesAndNewlines), !comp.isEmpty {
            let cleanComp = comp.replacingOccurrences(of: " ", with: "_")
                .replacingOccurrences(of: "[^a-zA-Z0-9_-]", with: "", options: .regularExpression)
            return "\(cleanName)-\(cleanComp)\(suffix).pdf"
        } else {
            return "\(cleanName)-Resume\(suffix).pdf"
        }
    }

    #if canImport(UIKit)
    @MainActor
    public static func exportHTMLToPDF(html: String, fileName: String) async throws -> URL {
        let printPageRenderer = UIPrintPageRenderer()
        let printFormatter = UIMarkupTextPrintFormatter(markupText: html)
        printPageRenderer.addPrintFormatter(printFormatter, startingAtPageAt: 0)

        // A4 Paper Size (595.2 x 841.8 pt at 72 dpi)
        let paperRect = CGRect(x: 0, y: 0, width: 595.2, height: 841.8)
        let printableRect = CGRect(x: 20, y: 20, width: 555.2, height: 801.8)

        printPageRenderer.setValue(NSValue(cgRect: paperRect), forKey: "paperRect")
        printPageRenderer.setValue(NSValue(cgRect: printableRect), forKey: "printableRect")

        let pdfData = NSMutableData()
        UIGraphicsBeginPDFContextToData(pdfData, paperRect, nil)
        printPageRenderer.prepare(forDrawingPages: NSRange(location: 0, length: printPageRenderer.numberOfPages))

        let bounds = UIGraphicsGetPDFContextBounds()
        for i in 0..<printPageRenderer.numberOfPages {
            UIGraphicsBeginPDFPage()
            printPageRenderer.drawPage(at: i, in: bounds)
        }
        UIGraphicsEndPDFContext()

        let tempURL = FileManager.default.temporaryDirectory.appendingPathComponent(fileName)
        try pdfData.write(to: tempURL, options: .atomic)
        return tempURL
    }
    #endif
}
