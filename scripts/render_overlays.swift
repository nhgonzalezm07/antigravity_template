import AppKit
import Foundation

struct OverlaySpec: Codable {
    let width: Int
    let height: Int
    let overlays: [OverlayItem]
}

struct OverlayItem: Codable {
    let id: String
    let file: String
    let start_sec: Double
    let end_sec: Double
    let layout: String
    let badge: String
    let title: String
    let subtitle: String
}

let specPath = CommandLine.arguments.count > 1
    ? CommandLine.arguments[1]
    : "assets/overlays/overlays_spec.json"

let data = try Data(contentsOf: URL(fileURLWithPath: specPath))
let spec = try JSONDecoder().decode(OverlaySpec.self, from: data)

let navy = NSColor(calibratedRed: 7/255, green: 33/255, blue: 70/255, alpha: 0.90)
let navyDeep = NSColor(calibratedRed: 7/255, green: 33/255, blue: 70/255, alpha: 0.95)
let blue = NSColor(calibratedRed: 20/255, green: 100/255, blue: 165/255, alpha: 1.0)
let cyan = NSColor(calibratedRed: 45/255, green: 204/255, blue: 205/255, alpha: 1.0)
let white = NSColor.white
let muted = NSColor(calibratedRed: 212/255, green: 228/255, blue: 247/255, alpha: 1.0)
let borderColor = NSColor(calibratedRed: 45/255, green: 204/255, blue: 205/255, alpha: 0.60)

func makeFont(_ name: String, size: CGFloat, weight: NSFont.Weight) -> NSFont {
    if let f = NSFont(name: name, size: size) {
        return f
    }
    return NSFont.systemFont(ofSize: size, weight: weight)
}

let badgeFont = makeFont("HelveticaNeue-Bold", size: 18, weight: .bold)
let titleFontLg = makeFont("HelveticaNeue-Bold", size: 42, weight: .bold)
let titleFontMd = makeFont("HelveticaNeue-Bold", size: 34, weight: .bold)
let subFont = makeFont("HelveticaNeue-Medium", size: 24, weight: .medium)
let subFontSm = makeFont("HelveticaNeue", size: 22, weight: .regular)

func drawRoundedBox(_ rect: NSRect, radius: CGFloat, fill: NSColor, stroke: NSColor? = nil, lineWidth: CGFloat = 2.0) {
    let path = NSBezierPath(roundedRect: rect, xRadius: radius, yRadius: radius)
    fill.setFill()
    path.fill()
    if let s = stroke {
        s.setStroke()
        path.lineWidth = lineWidth
        path.stroke()
    }
}

func drawAccentBar(_ rect: NSRect, radius: CGFloat = 4) {
    let path = NSBezierPath(roundedRect: rect, xRadius: radius, yRadius: radius)
    cyan.setFill()
    path.fill()
}

func drawText(_ text: String, in rect: NSRect, font: NSFont, color: NSColor, align: NSTextAlignment = .left, lineSpacing: CGFloat = 4) {
    let para = NSMutableParagraphStyle()
    para.alignment = align
    para.lineSpacing = lineSpacing
    let attrs: [NSAttributedString.Key: Any] = [
        .font: font,
        .foregroundColor: color,
        .paragraphStyle: para
    ]
    NSString(string: text).draw(in: rect, withAttributes: attrs)
}

let W = CGFloat(spec.width)
let H = CGFloat(spec.height)

for item in spec.overlays {
    let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil,
        pixelsWide: spec.width,
        pixelsHigh: spec.height,
        bitsPerSample: 8,
        samplesPerPixel: 4,
        hasAlpha: true,
        isPlanar: false,
        colorSpaceName: .deviceRGB,
        bytesPerRow: 0,
        bitsPerPixel: 0
    )!
    rep.size = NSSize(width: W, height: H)

    NSGraphicsContext.saveGraphicsState()
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!
    NSGraphicsContext.current = ctx

    NSColor.clear.setFill()
    NSRect(x: 0, y: 0, width: W, height: H).fill()

    // Coordinate origin in AppKit is bottom-left.
    let marginX = W * 0.05
    let marginY = H * 0.06

    switch item.layout {
    case "top_left_card":
        let boxW: CGFloat = 680
        let boxH: CGFloat = 152
        let boxX = marginX
        let boxY = H - marginY - boxH
        let box = NSRect(x: boxX, y: boxY, width: boxW, height: boxH)
        drawRoundedBox(box, radius: 18, fill: navy, stroke: borderColor, lineWidth: 2)
        drawAccentBar(NSRect(x: boxX + 22, y: boxY + 26, width: 7, height: boxH - 52))
        // Badge pill
        let badgeRect = NSRect(x: boxX + 46, y: boxY + boxH - 48, width: 250, height: 28)
        drawRoundedBox(badgeRect, radius: 8, fill: blue)
        drawText(item.badge, in: NSRect(x: badgeRect.minX + 10, y: badgeRect.minY + 3, width: badgeRect.width - 20, height: 24), font: badgeFont, color: cyan, align: .center)
        drawText(item.title, in: NSRect(x: boxX + 46, y: boxY + 52, width: boxW - 72, height: 48), font: titleFontMd, color: white)
        drawText(item.subtitle, in: NSRect(x: boxX + 46, y: boxY + 20, width: boxW - 72, height: 34), font: subFontSm, color: muted)

    case "lower_third":
        let boxW: CGFloat = 760
        let boxH: CGFloat = 150
        let boxX = marginX
        let boxY = marginY
        let box = NSRect(x: boxX, y: boxY, width: boxW, height: boxH)
        drawRoundedBox(box, radius: 18, fill: navy, stroke: borderColor, lineWidth: 2)
        drawAccentBar(NSRect(x: boxX + 22, y: boxY + 24, width: 7, height: boxH - 48))
        let badgeRect = NSRect(x: boxX + 46, y: boxY + boxH - 46, width: 260, height: 28)
        drawRoundedBox(badgeRect, radius: 8, fill: blue)
        drawText(item.badge, in: NSRect(x: badgeRect.minX + 10, y: badgeRect.minY + 3, width: badgeRect.width - 20, height: 24), font: badgeFont, color: cyan, align: .center)
        drawText(item.title, in: NSRect(x: boxX + 46, y: boxY + 52, width: boxW - 72, height: 48), font: titleFontMd, color: white)
        drawText(item.subtitle, in: NSRect(x: boxX + 46, y: boxY + 18, width: boxW - 72, height: 34), font: subFontSm, color: muted)

    case "right_callout":
        let boxW: CGFloat = 560
        let boxH: CGFloat = 190
        let boxX = W - marginX - boxW
        let boxY = H - marginY - boxH
        let box = NSRect(x: boxX, y: boxY, width: boxW, height: boxH)
        drawRoundedBox(box, radius: 18, fill: navy, stroke: borderColor, lineWidth: 2)
        drawAccentBar(NSRect(x: boxX + 22, y: boxY + 26, width: 7, height: boxH - 52))
        let badgeRect = NSRect(x: boxX + 46, y: boxY + boxH - 48, width: 250, height: 28)
        drawRoundedBox(badgeRect, radius: 8, fill: blue)
        drawText(item.badge, in: NSRect(x: badgeRect.minX + 10, y: badgeRect.minY + 3, width: badgeRect.width - 20, height: 24), font: badgeFont, color: cyan, align: .center)
        drawText(item.title, in: NSRect(x: boxX + 46, y: boxY + 86, width: boxW - 70, height: 48), font: titleFontMd, color: white)
        drawText(item.subtitle, in: NSRect(x: boxX + 46, y: boxY + 18, width: boxW - 70, height: 68), font: subFontSm, color: muted, lineSpacing: 8)

    case "bottom_center_pill":
        let boxW: CGFloat = 560
        let boxH: CGFloat = 112
        let boxX = (W - boxW) / 2
        let boxY = marginY + 12
        let box = NSRect(x: boxX, y: boxY, width: boxW, height: boxH)
        drawRoundedBox(box, radius: 24, fill: navyDeep, stroke: cyan, lineWidth: 2.5)
        drawText(item.badge, in: NSRect(x: boxX + 24, y: boxY + boxH - 36, width: boxW - 48, height: 24), font: badgeFont, color: cyan, align: .center)
        drawText(item.title, in: NSRect(x: boxX + 24, y: boxY + 18, width: boxW - 48, height: 50), font: titleFontLg, color: white, align: .center)

    case "bottom_center_banner":
        let boxW: CGFloat = 1040
        let boxH: CGFloat = 114
        let boxX = (W - boxW) / 2
        let boxY = marginY
        let box = NSRect(x: boxX, y: boxY, width: boxW, height: boxH)
        drawRoundedBox(box, radius: 18, fill: navyDeep, stroke: borderColor, lineWidth: 2)
        let badgeRect = NSRect(x: boxX + 26, y: boxY + (boxH - 42) / 2, width: 92, height: 42)
        drawRoundedBox(badgeRect, radius: 10, fill: blue)
        drawText(item.badge, in: NSRect(x: badgeRect.minX, y: badgeRect.minY + 9, width: badgeRect.width, height: 24), font: badgeFont, color: cyan, align: .center)
        drawText(item.title, in: NSRect(x: boxX + 144, y: boxY + 52, width: boxW - 170, height: 42), font: titleFontMd, color: white)
        drawText(item.subtitle, in: NSRect(x: boxX + 144, y: boxY + 16, width: boxW - 170, height: 32), font: subFontSm, color: muted)

    case "center_cta":
        let boxW: CGFloat = 1020
        let boxH: CGFloat = 200
        let boxX = (W - boxW) / 2
        let boxY = marginY + 34
        let box = NSRect(x: boxX, y: boxY, width: boxW, height: boxH)
        drawRoundedBox(box, radius: 22, fill: navyDeep, stroke: cyan, lineWidth: 2.5)
        drawAccentBar(NSRect(x: boxX + (boxW - 120) / 2, y: boxY + boxH - 18, width: 120, height: 6))
        drawText(item.badge, in: NSRect(x: boxX + 40, y: boxY + boxH - 54, width: boxW - 80, height: 26), font: badgeFont, color: cyan, align: .center)
        drawText(item.title, in: NSRect(x: boxX + 40, y: boxY + 72, width: boxW - 80, height: 60), font: titleFontLg, color: white, align: .center)
        drawText(item.subtitle, in: NSRect(x: boxX + 40, y: boxY + 26, width: boxW - 80, height: 40), font: subFont, color: muted, align: .center)

    default:
        break
    }

    NSGraphicsContext.restoreGraphicsState()

    let outURL = URL(fileURLWithPath: item.file)
    try FileManager.default.createDirectory(at: outURL.deletingLastPathComponent(), withIntermediateDirectories: true)
    let png = rep.representation(using: .png, properties: [:])!
    try png.write(to: outURL)
    print("Rendered \(item.file) (\(spec.width)x\(spec.height))")
}
