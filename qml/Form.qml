import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property string title
    required property var fields
    required property var commands
    signal fieldChanged(int position, var data, bool choicesChanged)
    property var available: []
    property bool working: false
    signal change(int index, var value)
    signal run(int index)
    signal reorder(int index, int source, int target)
    color: "#191520"
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 12
        Text {
            Layout.fillWidth: true; text: page.title; horizontalAlignment: Text.AlignRight
            font { family: "Tajawal"; pixelSize: 21; bold: true }
            color: "#f5ebff"; wrapMode: Text.Wrap
        }
        Flickable {
            id: scroll
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true; contentHeight: stack.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            Column {
                id: stack
                width: scroll.width-10; spacing: 5
                Repeater {
                    model: page.fields.length
                    delegate: Loader {
                        id: row
                        required property int index
                        property var field: page.fields[index]
                        property var options: page.fields[index].choices || []
                        Connections {
                            target: page
                            function onFieldChanged(position, data, choicesChanged) {
                                if (position !== row.index) return
                                if (choicesChanged) row.options = data.choices
                                row.field = data
                            }
                        }
                        width: stack.width
                        visible: field.shown
                        enabled: field.active && (!page.working || field.kind==="note" || field.kind==="progress")
                        opacity: enabled ? 1 : 0.55
                        sourceComponent: components[page.fields[index].kind]
                        readonly property var components: ({heading: heading, text: input, memo: memo, preview: preview, radio: toggle,
                            check: toggle, note: note, combo: combo, number: number, button: action,
                            progress: meter, list: list})
                        function submit(value) { page.change(index, value) }
                        Component {
                            id: heading
                            Text {
                                topPadding: 9; bottomPadding: 4
                                text: row.field.label; horizontalAlignment: Text.AlignRight
                                color: "#d5bbff"; font { family: "Tajawal"; pixelSize: 17; bold: true }
                            }
                        }
                        Component {
                            id: note
                            Text {
                                padding: 6; text: row.field.label; wrapMode: Text.Wrap
                                color: "#cdc2df"; font { family: "Tajawal"; pixelSize: 14 }
                                textFormat: row.field.link ? Text.RichText : Text.PlainText
                                font.bold: row.field.bold; font.italic: row.field.italic
                                onLinkActivated: url => { if (row.field.link && url.startsWith("https://")) Qt.openUrlExternally(url) }
                                horizontalAlignment: Text.AlignRight
                            }
                        }
                        Component {
                            id: toggle
                            AbstractButton {
                                id: choice
                                implicitHeight: Math.max(43, caption.implicitHeight+12)
                                Accessible.name: row.field.label
                                Accessible.checked: row.field.value
                                onClicked: row.submit(!row.field.value)
                                background: Rectangle {
                                    radius: row.field.value ? 22 : 11
                                    color: row.field.value ? "#503c75" : choice.hovered ? "#3c344c" : "#2c2638"
                                    border.width: choice.visualFocus ? 2 : 0; border.color: "#e6d1ff"
                                    Behavior on radius { NumberAnimation { duration: 150 } }
                                    Behavior on color { ColorAnimation { duration: 140 } }
                                }
                                Text {
                                    id: caption
                                    width: parent.width-62; x: 12; anchors.verticalCenter: parent.verticalCenter
                                    text: row.field.label; wrapMode: Text.Wrap; textFormat: Text.PlainText
                                    horizontalAlignment: Text.AlignRight; color: "#f3edff"
                                    font { family: "Tajawal"; pixelSize: 15; bold: true }
                                }
                                Rectangle {
                                    anchors.right: parent.right; anchors.rightMargin: 14
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 21; height: 21; radius: row.field.kind==="radio" ? 11 : 6
                                    color: row.field.value ? "#93efd6" : "transparent"
                                    border.color: row.field.value ? "#93efd6" : "#b9afc9"
                                    Text { anchors.centerIn: parent; text: row.field.value ? "✓" : ""; color: "#193f37"; font.bold: true }
                                }
                            }
                        }
                        Component {
                            id: input
                            TextField {
                                objectName: "field"+row.index
                                echoMode: row.field.password ? TextInput.Password : TextInput.Normal
                                readOnly: row.field.readonly
                                text: row.field.value; placeholderText: row.field.label || row.field.hint
                                selectByMouse: true; horizontalAlignment: Text.AlignRight
                                color: "#ffffff"; placeholderTextColor: "#c2b6d4"; padding: 12
                                font { family: "Tajawal"; pixelSize: 16 }
                                background: Rectangle { color: "#272131"; radius: 14; border.color: parent.activeFocus ? "#ceacff" : "#5a5068" }
                                onTextEdited: row.submit(text)
                                onAccepted: if (row.index === 0) page.run(0)
                            }
                        }
                        Component {
                            id: preview
                            Image { source: row.field.value; cache: false; fillMode: Image.PreserveAspectFit; height: 58 }
                        }
                        Component {
                            id: memo
                            ScrollView {
                                implicitHeight: 180
                                TextArea {
                                    text: row.field.value; wrapMode: TextEdit.Wrap
                                    color: "#f5edff"; padding: 12; font.pixelSize: 15
                                    selectByMouse: true
                                    background: Rectangle { radius: 12; color: "#2b2637" }
                                    onTextChanged: if (activeFocus && text!==row.field.value) row.submit(text)
                                }
                            }
                        }
                        Component {
                            id: action
                            ActionTile { implicitHeight: 40; label: row.field.label; tip: label; symbol: row.field.color ? "format_paint" : "chevron_left"; showLabel: true; onClicked: row.submit(true)
                                Rectangle { visible: !!row.field.color; color: row.field.color || "transparent"; width: 25; height: 25; radius: 13; x:14; y:7; border.color:"#c4b8d5" }
                            }
                        }
                        Component {
                            id: combo
                            ComboBox {
                                model: row.options; currentIndex: row.field.value
                                editable: row.field.editable
                                editText: row.field.text
                                onEditTextChanged: if (editable && activeFocus && !popup.visible && editText!==row.field.text && currentIndex===row.field.value) row.submit(editText)
                                onActivated: index => row.submit(index)
                                implicitHeight: 43; font.family: "Tajawal"; font.pixelSize: 15
                                palette.buttonText: "#faf5ff"; palette.windowText: "#faf5ff"
                                palette.text: "#faf5ff"; palette.base: "#332c40"; palette.window: "#332c40"
                                background: Rectangle { radius: 13; color: "#332c40"; border.color: "#675878" }
                            }
                        }
                        Component {
                            id: number
                            RowLayout {
                                Slider { Layout.fillWidth: true; from: row.field.minimum; to: row.field.maximum; value: row.field.value; stepSize: row.field.step; onMoved: row.submit(value) }
                                SpinBox {
                                    editable: true; from: row.field.minimum; to: row.field.maximum
                                    stepSize: row.field.step; value: row.field.value
                                    textFromValue: v => String(v / row.field.scale)
                                    valueFromText: s => Math.round(Number(s) * row.field.scale)
                                    validator: DoubleValidator { bottom: row.field.minimum/row.field.scale; top: row.field.maximum/row.field.scale; locale: "en_US" }
                                    onValueModified: row.submit(value)
                                }
                                Text { text: row.field.label; color: "#e3d4ff"; font.pixelSize: 15 }
                            }
                        }
                        Component {
                            id: meter
                            ProgressBar { from: 0; to: Math.max(1, row.field.maximum); value: row.field.value; indeterminate: row.field.maximum===0 }
                        }
                        Component {
                            id: list
                            ListView {
                                id: records
                                implicitHeight: Math.min(245, Math.max(65, contentHeight))
                                clip: true; model: row.options
                                spacing: 3
                                currentIndex: row.field.current
                                ScrollBar.vertical: ScrollBar {}
                                delegate: Rectangle {
                                    id: record
                                    required property int index
                                    required property string modelData
                                    width: records.width; height: 42; radius: 13
                                    color: row.field.current === index ? "#574477" : "#302a3e"
                                    Text {
                                        text: (row.field.checkbox ? (row.field.value[record.index] ? "☑  " : "☐  ") : "") + record.modelData
                                        anchors.fill: parent; anchors.leftMargin: 40; anchors.rightMargin: 14
                                        horizontalAlignment: Text.AlignRight; verticalAlignment: Text.AlignVCenter
                                        font.family: row.field.fonts[record.index] || "Tajawal"
                                        font.pixelSize: 16; color: "#f4edff"; elide: Text.ElideRight
                                        textFormat: Text.PlainText
                                    }
                                    TapHandler { onTapped: row.submit(record.index) }
                                    Text {
                                        text: "☰"; visible: row.field.reorder; color: "#cfb8ef"
                                        x: 6; width: 30; height: 42; verticalAlignment: Text.AlignVCenter
                                        MouseArea {
                                            anchors.fill: parent; preventStealing: true
                                            cursorShape: Qt.OpenHandCursor
                                            onReleased: mouse => {
                                                const pos = mapToItem(records.contentItem,mouse.x,mouse.y)
                                                page.reorder(row.index,record.index,records.indexAt(pos.x,pos.y))
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        GridLayout {
            Layout.fillWidth: true; columns: 2; columnSpacing: 8; rowSpacing: 7
            layoutDirection: Qt.RightToLeft
            Repeater {
                model: page.commands
                delegate: ActionTile {
                    required property int index
                    required property var modelData
                    Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 44
                    label: modelData.label; tip: label; symbol: modelData.icon
                    showLabel: true; accent: index===0; enabled: !!page.available[index]
                    onClicked: page.run(index)
                }
            }
        }
    }
}
