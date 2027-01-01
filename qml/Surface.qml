import QtQuick

Rectangle {
    id: surface
    required property string kind
    required property url logo
    required property var entries
    property var selection: []
    property var available: []
    property int current: 0
    signal trigger(int index)
    readonly property bool nav: kind === "navigation"
    readonly property bool tools: kind === "tools"
    readonly property bool library: kind === "library"
    readonly property bool publish: kind === "publish" || kind === "context"
    color: tools ? "#211d2b" : "#1c1825"
    radius: tools ? 27 : 23

    Row {
        id: brand
        visible: surface.nav
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        spacing: 10
        Text {
            text: "المُطَرِّس بلس"
            color: "#f1e7ff"
            font { family: "Tajawal"; pixelSize: 22; bold: true }
            anchors.verticalCenter: parent.verticalCenter
        }
        Image { source: surface.logo; width: 48; height: 48; sourceSize.width: 96 }
    }
    Text {
        visible: surface.library
        anchors { top: parent.top; topMargin: 5; horizontalCenter: parent.horizontalCenter }
        text: parent.width < 155 ? "الصفحات" : "الصفحات والفصول"
        color: "#d9c1fa"
        font { family: "Tajawal"; pixelSize: 15; bold: true }
    }
    Repeater {
        model: surface.entries
        delegate: ActionTile {
            required property var modelData
            required property int index
            readonly property bool last: index === surface.entries.length-1
            readonly property real unit: surface.nav ? Math.min(119,(surface.width-brand.width-174)/6)
                                         : surface.tools ? Math.min(54,(surface.width-12)/11)
                                         : surface.publish ? (surface.width-18)/3 : (surface.width-16)/2
            symbol: modelData.symbol
            label: modelData.label
            tip: modelData.tip
            objectName: surface.kind + index
            selected: (surface.nav && !last) ? surface.current === index : !!surface.selection[index]
            enabled: surface.available[index] !== false
            accent: (surface.nav && last && !selected) || (surface.kind === "publish" && index===0) || (surface.library && last)
            connected: (surface.nav || surface.tools) && !last
            start: connected && index === 0
            end: connected && index === surface.entries.length-2
            showLabel: surface.publish || (surface.library && (last ? surface.width>130 : unit>94)) ||
                       (surface.nav && (last || unit>95))
            width: surface.nav && last ? 112 : surface.library && last ? surface.width-18 : unit-3
            height: surface.kind === "context" ? 38 : surface.library ? 39 : surface.tools ? 42 : 46
            x: surface.nav ? (last ? 10 : surface.width-brand.width-35-(index+1)*unit)
               : surface.library ? (last ? 9 : surface.width-7-(index+1)*unit)
               : surface.width/2 + (surface.entries.length/2-index-1)*unit+1.5
            y: surface.library ? (last ? 72 : 28) : (surface.height-height)/2
            onClicked: {
                if (surface.nav && !last) surface.current = index
                surface.trigger(index)
            }
        }
    }
}
