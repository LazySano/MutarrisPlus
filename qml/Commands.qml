import QtQuick
import QtQuick.Layouts

Rectangle {
    id: strip
    required property var commands
    property var available: []
    signal trigger(int index)
    radius: 20
    color: "#221e2c"
    RowLayout {
        anchors.fill: parent
        anchors.margins: 4
        spacing: 4
        layoutDirection: Qt.RightToLeft
        Repeater {
            model: strip.commands
            delegate: ActionTile {
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.fillHeight: true
                label: modelData.label
                tip: modelData.tip
                symbol: modelData.icon
                showLabel: width >= 118
                accent: index === 0
                enabled: strip.available[index] !== false
                connected: true
                start: index === 0
                end: index === strip.commands.length-1
                onClicked: strip.trigger(index)
            }
        }
    }
}
