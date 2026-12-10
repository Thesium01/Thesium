from pathlib import Path
import sys
import json

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'python_packages'))
sys.stdout.reconfigure(encoding='utf-8')
import xlwt
import xlrd
import openpyxl

source_path=HERE.parent/'Base_Thesium.xlsx'
if not source_path.exists():
    source_path=HERE/'base_intermediaria.xlsx'
source=openpyxl.load_workbook(source_path,data_only=True)
target=xlwt.Workbook(encoding='utf-8')
palette={}
def rgb_index(color,default):
    if color is None:return default
    if color.type!='rgb' or not isinstance(color.rgb,str):return default
    value=color.rgb[-6:]
    if value=='FFFFFF':return 1
    if value=='000000':return 0
    if value not in palette:
        idx=8+len(palette)
        if idx>63:return default
        palette[value]=idx
        target.set_colour_RGB(idx,*[int(value[i:i+2],16) for i in [0,2,4]])
    return palette[value]

styles={}
for sheet in source.worksheets:
    dest=target.add_sheet(sheet.title,cell_overwrite_ok=False)
    dest.show_grid=False
    freeze=sheet.freeze_panes
    if freeze:
        from openpyxl.utils.cell import coordinate_to_tuple
        r,c=coordinate_to_tuple(freeze)
        dest.set_panes_frozen(True)
        dest.set_horz_split_pos(r-1)
        dest.set_vert_split_pos(c-1)
        dest.set_remove_splits(True)
    for dim in sheet.column_dimensions.values():
        first=dim.min or 1;last=dim.max or first
        for j in range(first-1,last):dest.col(j).width=min(65535,int((dim.width or 13)*256))
    for n,dim in sheet.row_dimensions.items():
        if dim.height:
            dest.row(n-1).height=int(dim.height*20)
            dest.row(n-1).height_mismatch=True
    for row in sheet.iter_rows():
        for cell in row:
            if cell.value is None:continue
            key=cell.style_id
            if key not in styles:
                st=xlwt.XFStyle()
                st.font.name=cell.font.name or 'Arial'
                st.font.height=int((cell.font.sz or 10)*20)
                st.font.bold=bool(cell.font.b)
                st.font.italic=bool(cell.font.i)
                st.font.colour_index=rgb_index(cell.font.color,0)
                st.alignment.wrap=1 if cell.alignment.wrap_text else 0
                st.alignment.horz={'left':1,'center':2,'right':3}.get(cell.alignment.horizontal,1)
                st.alignment.vert={'top':0,'center':1,'bottom':2}.get(cell.alignment.vertical,0)
                if cell.fill.patternType=='solid':
                    st.pattern.pattern=1
                    st.pattern.pattern_fore_colour=rgb_index(cell.fill.fgColor,1)
                st.num_format_str=cell.number_format or 'General'
                styles[key]=st
            dest.write(cell.row-1,cell.column-1,cell.value,styles[key])
out=HERE.parent/'Base_Thesium.xls'
target.save(str(out))

# Ler o BIFF8 final e conferir todos os valores em relação ao arquivo de origem.
verified=xlrd.open_workbook(str(out),formatting_info=True)
assert verified.nsheets==len(source.worksheets)
count=0
for sheet in source.worksheets:
    legacy=verified.sheet_by_name(sheet.title)
    for row in sheet.iter_rows():
        for cell in row:
            if cell.value is None:continue
            assert legacy.cell_value(cell.row-1,cell.column-1)==cell.value,(sheet.title,cell.coordinate)
            count+=1
assert out.read_bytes()[:8]==bytes.fromhex('D0CF11E0A1B11AE1')
print(f'XLS BIFF8 conferido: {verified.nsheets} abas, {count} valores preservados.')
