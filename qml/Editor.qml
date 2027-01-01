import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Rectangle {
    id: panel
    color: "#25212f"
    required property var rows
    signal change(int row, int col, int value)
    signal updated(int r, int c, var value)

    ColumnLayout {
        anchors.fill: parent
        spacing: 6
        Repeater {
            model: panel.rows.length
            delegate: RowLayout {
                id: line
                required property int index
                Layout.fillWidth: true
                spacing: 4
                layoutDirection: Qt.RightToLeft
                Repeater {
                    model: panel.rows[line.index].length
                    delegate: Loader {
                        id: cell
                        required property int index
                        property var entry: panel.rows[line.index][index]
                        Layout.fillWidth: true
                        Layout.preferredWidth: entry.weight
                        Layout.preferredHeight: 38
                        enabled: entry.active
                        opacity: enabled ? 1 : 0.46
                        function submit(value) { panel.change(line.index, index, value) }
                        Connections {
                            target: panel
                            function onUpdated(r,c,value) {
                                if (r===line.index && c===cell.index) cell.entry=value
                            }
                        }
                        sourceComponent: entry.type==="combo" ? menu : entry.type==="spin" ? number : button
                        Component {
                            id: button
                            ActionTile {
                                label: cell.entry.label; tip: cell.entry.help || label
                                symbol: cell.entry.icon
                                selected: !!cell.entry.value
                                showLabel: !!cell.entry.label && (!symbol || !!cell.entry.showLabel)
                                connected: true; start: cell.index===0
                                end: cell.index===panel.rows[line.index].length-1
                                onClicked: cell.submit(1)
                                Rectangle {
                                    visible: !!cell.entry.swatch
                                    anchors.left: parent.left
                                    anchors.leftMargin: 8
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 14; height: 14; radius: 7
                                    color: cell.entry.swatch || "transparent"
                                    border.width: 1.5
                                    border.color: "#e6dcff"
                                }
                                Canvas {
                                    visible: cell.entry.type==="align"
                                    anchors.centerIn: parent
                                    width: 20; height: 18
                                    property color stroke: parent.ink
                                    onStrokeChanged: requestPaint()
                                    onPaint: {
                                        let ctx=getContext("2d")
                                        ctx.clearRect(0,0,width,height)
                                        ctx.fillStyle=stroke
                                        for (let i=0;i<4;i++) {
                                            const len=cell.index===3 || (cell.index===2 && i<3) || i%2===0 ? 18 : 11
                                            const x=cell.index===4 ? 1 : cell.index===1 ? (width-len)/2 : 19-len
                                            ctx.fillRect(x,1+i*5,len,2)
                                        }
                                    }
                                }
                            }
                        }
                        Component {
                            id: menu
                            ComboBox {
                                model: cell.entry.options
                                currentIndex: cell.entry.value
                                Accessible.name: cell.entry.label
                                onActivated: idx => cell.submit(idx)
                                font { family: "Tajawal"; pixelSize: 14; bold: true }
                                contentItem: Text {
                                    text: parent.displayText; color: "#f2eaff"
                                    font: parent.font; verticalAlignment: Text.AlignVCenter
                                    horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                                }
                                indicator: Text { text: "⌄"; color:"#dbbeff"; x: 8; y: 4; font.pixelSize: 17 }
                                background: Rectangle { color:"#191420"; radius: 13; border.color: parent.activeFocus ? "#d6baff" : "#534668" }
                                delegate: ItemDelegate {
                                    required property int index
                                    required property string modelData
                                    width: ListView.view.width; height: 38
                                    contentItem: Text {
                                        text: modelData; color:"#f7ebff"; horizontalAlignment: Text.AlignHCenter
                                        font.family: cell.entry.label==="الخط" ? modelData : "Tajawal"
                                        font.pixelSize: 15; verticalAlignment: Text.AlignVCenter
                                    }
                                    background: Rectangle { color: parent.hovered || parent.index===cell.entry.value ? "#5c427c" : "#312939" }
                                }
                            }
                        }
                        Component {
                            id: number
                            SpinBox {
                                id: spin
                                from: cell.entry.minimum; to: cell.entry.maximum
                                stepSize: cell.entry.step; value: cell.entry.value
                                editable: true; wheelEnabled: true
                                Accessible.name: cell.entry.label
                                onValueModified: cell.submit(value)
                                ToolTip.text: cell.entry.label; ToolTip.visible: hovered; ToolTip.delay: 480
                                padding: 2; rightPadding: 19
                                textFromValue: v => String(v) + cell.entry.suffix
                                valueFromText: s => parseInt(s, 10)
                                validator: RegularExpressionValidator { regularExpression: /-?[0-9]+(px|%|°)?/ }
                                contentItem: TextInput {
                                    text: spin.displayText; selectByMouse: true; validator: spin.validator
                                    color:"#ffffff"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                    font.pixelSize: 13
                                    onActiveFocusChanged: if (activeFocus) selectAll()
                                }
                                background: Rectangle { radius: 12; color:"#191420"; border.color: spin.activeFocus ? "#d6baff" : "#584968" }
                                up.indicator: Text { width: 18; height:19; x:spin.width-width; color:"#a0efd6"; text:"+"; font.pixelSize:16 }
                                down.indicator: Text { width:18; height:19; x:spin.width-width; y:19; color:"#ddc8ff"; text:"−"; font.pixelSize:16 }
                            }
                        }
                    }
                }
            }
        }
    }
}
