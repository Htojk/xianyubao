"""Select or create one seller property and verify the resulting value field."""
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeout

PROP="#itemProperties_0_propertyName"
VALUES='input[id^="itemProperties_0_propertyValues_"][id$="_propertyValue"]'
MENU=".ant-select-dropdown:visible"


def visible(locator, timeout=800):
    try:
        locator.wait_for(state="visible",timeout=timeout)
        return True
    except PlaywrightTimeout:
        return False


def confirm_input(field):
    # Let the control handle Enter, but never let it implicitly submit the form.
    field.evaluate("""el => el.addEventListener('keydown', e => {
        if (e.key === 'Enter') e.preventDefault()
    }, {once:true})""")
    field.press("Enter")


def select_axis(page,axis,action):
    selector=page.locator(PROP)
    action(selector.click)
    menu=page.locator(MENU)
    exact=re.compile(r"^\s*"+re.escape(axis)+r"\s*$")
    option=page.locator(".ant-select-item-option:visible").filter(has_text=exact)
    editable=selector.is_editable()
    if not option.count() and editable:
        action(lambda:selector.fill(axis))
    inline=menu.locator('input:visible:not([readonly]):not([type=file])')
    if not editable and not menu.get_by_text(re.compile("自定义")).count() and not inline.count():
        # Some fixed lists only mount options as they scroll.
        for _ in range(24):
            if option.count():
                break
            action(lambda:selector.press("ArrowDown"))
    if visible(option):
        action(option.click)
    else:
        page.seller_stage="自定义规格名 "+axis
        create=menu.get_by_text(re.compile(
            r"^\s*[+＋]?\s*(?:新增|添加|创建|自定义|使用)(?:规格(?:名(?:称)?|类型)?)?\s*[:：]?\s*"
            r"[「“‘【]?"+re.escape(axis)+r"[」”’】]?\s*$"))
        custom=menu.get_by_text(re.compile(r"^[+＋]?\s*(?:添加)?自定义(?:规格(?:名称|名|类型)?)?$"))
        if create.count()==1:
            action(create.click)
        elif inline.count()==1 or custom.count()==1:
            if not inline.count():
                action(custom.click)
            panel=page.locator(MENU+", .ant-modal:visible, .ant-popover:visible")
            field=panel.locator('input:visible:not([readonly]):not([type=file])')
            if not visible(field,1800):
                raise ValueError("未找到自定义规格名称输入框")
            action(lambda:field.fill(axis))
            confirm=panel.get_by_role("button",name=re.compile(r"^(确\s*定|确\s*认|添加|新增|保存)$"))
            if confirm.count()==1:
                action(confirm.click)
            else:
                action(lambda:confirm_input(field))
        elif editable and selector.input_value()==axis:
            action(lambda:confirm_input(selector))
        else:
            raise ValueError(f"工作台未提供「{axis}」或可用的自定义规格入口")
    first=page.locator(VALUES).first
    if not visible(first,3000):
        raise ValueError(f"工作台未接受规格名「{axis}」，请核对自定义规格入口")
    label=selector.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' ant-select ')][1]").locator(
        ".ant-select-selection-item:visible").filter(has_text=exact)
    placeholder=(first.get_attribute("placeholder") or "").strip()
    if not placeholder.endswith(axis) and label.count()!=1:
        raise ValueError(f"规格名「{axis}」回读不一致，已暂停填写")
