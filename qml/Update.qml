import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property string version
    required property string installed
    required property string title
    required property string notes
    required property string packageInfo
    required property bool canInstall
    property bool busy: false
    property real fraction: 0
    property string status: ""
    property bool failure: false
    signal install()
    signal skip()
    signal later()
    signal browse()
    color: "#191520"
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 14
        RowLayout {
            Layout.fillWidth: true
            Rectangle {
                implicitWidth: 102; implicitHeight: 40; radius: 20
                color: "#91efd3"
                Text { anchors.centerIn: parent; text: "v" + page.version; color: "#123c32"; font.bold: true; font.pixelSize: 17 }
            }
            Text {
                Layout.fillWidth: true; horizontalAlignment: Text.AlignRight
                text: "يتوفّر تحديث جديد"; color: "#f7efff"
                font { family: "Tajawal"; pixelSize: 26; bold: true }
            }
        }
        Text {
            Layout.fillWidth: true; horizontalAlignment: Text.AlignRight
            font { family: "Tajawal"; pixelSize: 15 }
            text: "الإصدار الحالي ‎v" + page.installed + "    •    " + page.packageInfo
            color: "#cec2da"; wrapMode: Text.Wrap
        }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true
            radius: 23; color: "#2b2536"
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16
                Text {
                    Layout.fillWidth: true; text: page.title
                    color: "#e5ceff"; textFormat: Text.PlainText
                    font { family: "Tajawal"; pixelSize: 18; bold: true }
                    horizontalAlignment: Text.AlignRight; elide: Text.ElideRight
                }
                Flickable {
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                    contentHeight: body.implicitHeight; boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}
                    TextEdit {
                        id: body
                        width: parent.width - 12; readOnly: true; selectByMouse: true
                        color: "#f3edf8"; wrapMode: TextEdit.Wrap; textFormat: TextEdit.MarkdownText
                        text: page.notes; font { family: "Tajawal"; pixelSize: 16 }
                    }
                }
            }
        }
        ProgressBar {
            Layout.fillWidth: true; visible: page.busy
            value: page.fraction; indeterminate: page.fraction < 0
        }
        Text {
            visible: text.length>0; text: page.status; textFormat: Text.PlainText
            Layout.fillWidth: true; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignRight
            color: page.failure ? "#ffb3b3" : "#91efd3"; font.pixelSize: 15
        }
        RowLayout {
            spacing: 8
            ActionTile { Layout.fillWidth: true; implicitHeight: 46; label: "صفحة الإصدار"; tip: label; symbol: "open_with"; showLabel: true; onClicked: page.browse() }
            ActionTile { Layout.fillWidth: true; implicitHeight: 46; visible: page.canInstall; enabled: !page.busy; label: "تحديث الآن"; tip: label; symbol: "download"; accent: true; showLabel: true; onClicked: page.install() }
        }
        RowLayout {
            spacing: 8
            ActionTile { Layout.fillWidth: true; implicitHeight: 40; enabled: !page.busy; label: "تخطّي هذا الإصدار"; tip: label; symbol: "chevron_left"; showLabel: true; onClicked: page.skip() }
            ActionTile { Layout.fillWidth: true; implicitHeight: 40; label: page.busy ? "إلغاء" : "لاحقًا"; tip: label; symbol: "close"; showLabel: true; onClicked: page.later() }
        }
    }
}
