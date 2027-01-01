import QtQuick
import QtQuick.Controls

AbstractButton {
    id: control
    required property string symbol
    required property string label
    required property string tip
    property bool selected: false
    property bool showLabel: false
    property bool accent: false
    property bool connected: false
    property bool start: false
    property bool end: false
    property color tone: accent ? "#92efd2" : selected ? "#d6baff" : "#322c40"
    property color ink: accent ? "#29203a" : selected ? "#251044" : "#ebe4f6"
    Behavior on ink { ColorAnimation { duration: 140 } }
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: label
    ToolTip.text: tip
    ToolTip.visible: hovered && !down
    ToolTip.delay: 540
    opacity: enabled ? 1 : 0.4
    scale: down ? 0.92 : 1
    Behavior on scale { SpringAnimation { spring: 5; damping: 0.55 } }
    background: Rectangle {
        property real curve: control.down ? 9 : control.selected ? height/2 : control.connected ? 5 : 16
        Behavior on curve { SpringAnimation { spring: 4; damping: 0.66 } }
        radius: Math.min(height/2, Math.max(0,curve))
        topLeftRadius: control.end && !control.down ? height/2 : radius
        bottomLeftRadius: topLeftRadius
        topRightRadius: control.start && !control.down ? height/2 : radius
        bottomRightRadius: topRightRadius
        color: control.tone
        Behavior on color { ColorAnimation { duration: 140 } }
        border.width: control.visualFocus ? 2 : 0
        border.color: "#ffcd94"
        Rectangle {
            anchors.fill: parent
            color: control.ink
            opacity: control.down ? 0.16 : control.hovered ? 0.09 : 0
            radius: parent.radius
            Behavior on opacity { NumberAnimation { duration: 100 } }
        }
    }
    contentItem: Item {
        Row {
            anchors.centerIn: parent
            spacing: control.width < 110 ? 3 : 6
            Text {
                visible: control.showLabel
                text: control.label
                color: control.ink
                font { family: "Tajawal"; pixelSize: control.width < 110 ? 14 : 15; bold: true }
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: control.symbol
                color: control.ink
                font { family: "Material Symbols Rounded"; pixelSize: control.width < 110 ? 18 : 22 }
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }
}
