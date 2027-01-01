import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: panel
    required property var schema
    property var numbers: []
    property var selected: []
    property var available: []
    signal adjust(int index, int value)
    signal activate(int index)
    color: "#25212f"
    ColumnLayout {
        anchors.fill: parent
        spacing: 8
        GridLayout {
            columns: 4; columnSpacing: 5; rowSpacing: 9
            layoutDirection: Qt.RightToLeft
            Layout.fillWidth: true
            Repeater {
                model: panel.schema
                delegate: ColumnLayout {
                    id: metric
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 4
                    Text {
                        text: metric.modelData.name
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        color: "#d6cce6"; font { family: "Tajawal"; pixelSize: 13 }
                    }
                    SpinBox {
                        id: spinner
                        Layout.fillWidth: true; Layout.preferredHeight: 38
                        from: metric.modelData.low; to: metric.modelData.high
                        stepSize: metric.modelData.step
                        value: panel.numbers[metric.index] ?? from
                        editable: true; wheelEnabled: true; padding: 0
                        rightPadding: 21; leftPadding: 2
                        Accessible.name: metric.modelData.name
                        onValueModified: panel.adjust(metric.index, value)
                        textFromValue: v => String(v) + metric.modelData.suffix
                        valueFromText: s => parseInt(s,10)
                        validator: RegularExpressionValidator { regularExpression: /-?[0-9]+(px|%|°)?/ }
                        background: Rectangle {
                            color: spinner.activeFocus ? "#463458" : "#18151f"
                            radius: spinner.activeFocus ? 9 : 15
                            border.color: spinner.activeFocus ? "#d7bbff" : "#493f59"
                            Behavior on radius { NumberAnimation { duration: 140 } }
                        }
                        contentItem: TextInput {
                            text: spinner.displayText; selectByMouse: true; color: "#fff6ff"
                            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                            font { pixelSize: 13; bold: true }
                            validator: spinner.validator
                            onActiveFocusChanged: if (activeFocus) selectAll()
                        }
                        up.indicator: Text {
                            x: spinner.width-23; width: 23; height: 19
                            text: "+"; font.pixelSize: 16; color: "#c5f7e7"
                            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                        }
                        down.indicator: Text {
                            x: spinner.width-23; y: 19; width: 23; height: 19
                            text: "−"; font.pixelSize: 16; color: "#d2b8f8"
                            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                        }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 3; layoutDirection: Qt.RightToLeft
            Repeater {
                model: ["منظور حر", "قناع قصّ", "عكس القناع", "إعادة الضبط"]
                delegate: ActionTile {
                    required property string modelData
                    required property int index
                    Layout.fillWidth: true; Layout.preferredWidth: index === 3 ? 40 : 98
                    implicitHeight: 37
                    label: modelData; tip: label; showLabel: index !== 3
                    symbol: index===3 ? "undo" : ""
                    selected: !!panel.selected[index]
                    enabled: panel.available[index]!==false
                    start: index===0; end: index===3; connected: true
                    onClicked: panel.activate(index)
                }
            }
        }
    }
}
