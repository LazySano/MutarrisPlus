import QtQuick

Rectangle {
    id: panel
    required property string kind
    required property url logo
    required property var entries
    property var available: []
    property var selection: []
    property var stopping: []
    property var tips: []
    signal trigger(int index)
    color: "#25212f"
    readonly property bool script: kind === "dialogue"
    readonly property real unit: (width - 10) / 2
    readonly property int offset: script ? 94 : 0

    Repeater {
        model: ["الصفحة", "الفصل كاملًا"]
        delegate: Text {
            required property string modelData
            required property int index
            x: index === 0 ? panel.width - panel.unit : 0
            y: panel.offset + 1
            width: panel.unit
            horizontalAlignment: Text.AlignHCenter
            text: modelData
            font { family: "Tajawal"; bold: true; pixelSize: 14 }
            color: index === 0 ? "#a4efda" : "#dfc7ff"
        }
    }
    Repeater {
        model: panel.entries
        delegate: ActionTile {
            required property int index
            required property var modelData
            readonly property bool primary: index < 12
            readonly property bool chapter: index % 6 >= 3
            readonly property int part: index % 3
            readonly property bool stoppingNow: !!panel.stopping[index]
            readonly property real edge: chapter ? panel.unit : panel.width
            readonly property real small: Math.min(35, panel.unit*0.205)
            objectName: panel.kind + index
            symbol: stoppingNow ? "close" : modelData.symbol
            tip: panel.tips[index] || modelData.tip
            label: stoppingNow ? "إيقاف" : modelData.label
            enabled: panel.available[index] !== false
            showLabel: !primary || part === 0
            connected: primary
            start: primary && part === 0
            end: primary && part === 2
            tone: stoppingNow ? "#992f42" : !primary ? (index===15 ? "#644597" : "#393348")
                  : part === 1 ? "#25433f" : part === 2 ? "#482f3b" : chapter ? "#543b76" : "#245650"
            ink: stoppingNow ? "#ffffff" : primary && part === 1 ? "#9bf7db"
                 : primary && part === 2 ? "#ffb4bd" : "#faf4ff"
            width: !primary ? panel.unit : part === 0 ? panel.unit-2*small-4 : small
            height: 38
            x: !primary ? (index%2 === 0 ? panel.width-panel.unit : 0)
               : edge - panel.unit + (part === 0 ? 2*(small+2) : part === 1 ? small+2 : 0)
            y: primary ? panel.offset+25+Math.floor(index/6)*44 : Math.floor((index-12)/2)*44
            onClicked: panel.trigger(index)
        }
    }
}
