from DrissionPage import Chromium

b = Chromium(39087)
tab = b.latest_tab

# Let's see if there is any hidden checkbox or required field that wasn't checked
info = tab.run_js("""
    const form = document.querySelector('form');
    const inputs = Array.from(document.querySelectorAll('input')).map(i => ({
        name: i.name,
        type: i.type,
        required: i.required,
        value: i.value,
        checked: i.checked,
        valid: i.checkValidity()
    }));
    const buttons = Array.from(document.querySelectorAll('button')).map(b => ({
        text: b.innerText,
        type: b.type,
        disabled: b.disabled
    }));
    return JSON.stringify({inputs, buttons});
""")
print(info)
