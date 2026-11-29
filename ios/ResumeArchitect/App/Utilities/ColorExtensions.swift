import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

extension Color {
    public static var appSecondaryBackground: Color {
        #if canImport(UIKit)
        return Color(uiColor: .secondarySystemBackground)
        #else
        return Color.gray.opacity(0.12)
        #endif
    }
}
