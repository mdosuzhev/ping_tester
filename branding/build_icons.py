from PIL import Image, ImageDraw
im = Image.new('RGBA',(1024,1024))
draw = ImageDraw.Draw(im)
draw.rounded_rectangle((36,36,988,988),232,'#dc623a')
draw.line([(145,535),(340,535),(446,267),(590,750),(695,535),(866,535)],'#fff7ea',79,joint='curve')
for ext in ('ico','icns','png'):
    im.save('branding/PingTest.'+ext)
