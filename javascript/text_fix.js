// Host side of Text Fix. Host JS: no arrow functions, no template literals.

// Called by the host when a "send to Text Fix" button is pressed: opens the tab.
// The host looks this function up by name: switch_to_<tab name>.
function switch_to_text_fix() {
    var buttons = gradioApp().querySelectorAll('#tabs > .tab-nav > button');
    for (var i = 0; i < buttons.length; i++) {
        if (buttons[i].textContent.trim() === 'Text Fix') {
            buttons[i].click();
            break;
        }
    }
    return Array.from(arguments);
}

// An icon in the row of tools under Generate, just left of Comic Lettering's when that is
// installed. It does what the button under the gallery does: sends the image the gallery
// shows to the Text Fix tab and opens it.
(function () {
    var NS = 'http://www.w3.org/2000/svg';

    function app() {
        return (typeof gradioApp === 'function') ? gradioApp() : document;
    }

    function icon() {
        var svg = document.createElementNS(NS, 'svg');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('fill', 'none');
        svg.setAttribute('stroke', 'currentColor');
        svg.setAttribute('stroke-width', '1.8');
        svg.setAttribute('stroke-linecap', 'round');
        svg.setAttribute('stroke-linejoin', 'round');
        svg.setAttribute('aria-hidden', 'true');
        // A capital A with a tick beside it: text, set right.
        var parts = ['M3.5 18L9 4.5l5.5 13.5', 'M5.4 13.5h7.2', 'M14.5 19l2.5 2.5 4.5-5.5'];
        for (var i = 0; i < parts.length; i++) {
            var path = document.createElementNS(NS, 'path');
            path.setAttribute('d', parts[i]);
            svg.appendChild(path);
        }
        return svg;
    }

    function toolButton(which) {
        var button = document.createElement('button');
        button.type = 'button';
        button.id = 'text_fix_tool_' + which;
        button.className = 'textfix-tool-btn lg secondary gradio-button tool';
        button.title = 'Fix the text on this image (Text Fix)';
        button.setAttribute('aria-label', 'Send image to Text Fix');
        button.appendChild(icon());
        button.addEventListener('click', function (event) {
            event.preventDefault();
            event.stopPropagation();
            var send = app().querySelector('#' + which + '_send_to_text_fix');
            if (send) {
                send.click();
            } else {
                switch_to_text_fix();
            }
        });
        return button;
    }

    // The icon takes the look of a tool button the host itself made, whatever the theme:
    // its classes, and the sizes and colors the browser worked out for it.
    var LOOK = ['backgroundColor', 'backgroundImage', 'borderTopColor', 'borderRightColor', 'borderBottomColor',
        'borderLeftColor', 'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth',
        'borderTopStyle', 'borderRightStyle', 'borderBottomStyle', 'borderLeftStyle', 'borderTopLeftRadius',
        'borderTopRightRadius', 'borderBottomLeftRadius', 'borderBottomRightRadius', 'boxShadow', 'color',
        'width', 'height', 'minWidth', 'maxWidth', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
        'marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'flexGrow', 'flexShrink', 'flexBasis', 'alignSelf'];

    function ownedByOthers(id) {
        return id.indexOf('sg_trigger_') === 0 || id.indexOf('comic_lettering_tool_') === 0;
    }

    function dress(button, row) {
        var others = row.querySelectorAll('button');
        var model = null;
        for (var i = 0; i < others.length; i++) {
            if (others[i] !== button && !ownedByOthers(others[i].id || '')) {
                model = others[i];
                break;
            }
        }
        if (!model) {
            return;
        }
        var classes = model.className.split(/\s+/).filter(function (name) {
            return name && name !== 'hidden';
        });
        button.className = 'textfix-tool-btn ' + classes.join(' ');
        var seen = window.getComputedStyle(model);
        for (var k = 0; k < LOOK.length; k++) {
            button.style[LOOK[k]] = seen[LOOK[k]];
        }
        button.style.display = 'inline-flex';
        button.style.alignItems = 'center';
        button.style.justifyContent = 'center';
    }

    function placeTool(which) {
        var root = app();
        var tools = root.querySelector('#' + which + '_tools');
        if (!tools) {
            return;
        }
        var row = tools.querySelector(':scope > div.form, :scope > div[style*="flex"]') || tools;
        var button = root.querySelector('#text_fix_tool_' + which) || toolButton(which);
        // Left of Comic Lettering's icon; without it, left of Style Grid's; else the last.
        var neighbour = root.querySelector('#comic_lettering_tool_' + which) ||
            root.querySelector('#sg_trigger_' + which);
        if (neighbour && neighbour.parentNode) {
            if (neighbour.previousSibling !== button) {
                neighbour.parentNode.insertBefore(button, neighbour);
            }
        } else if (button.parentNode !== row) {
            row.appendChild(button);
        }
        dress(button, button.parentNode || row);
    }

    // The tools row appears some time after the page script runs, and the other
    // extensions add their buttons later still: look for a while, then stop.
    var tries = 0;
    var timer = setInterval(function () {
        tries += 1;
        placeTool('txt2img');
        placeTool('img2img');
        if (tries > 120) {
            clearInterval(timer);
        }
    }, 500);
})();
