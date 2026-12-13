from flask import render_template, request

from N5_QLSuaXeApp import app, dao


@app.route('/')
def index():
    hangMucs = dao.load_hangMucs(kw_hm=request.args.get('kw_hm'))
    linhKiens = dao.load_linhKiens(kw_lk=request.args.get('kw_lk'))

    return render_template('index.html', hangMucs=hangMucs, linhKiens=linhKiens)

@app.route('/login')
def login_view():
    return render_template('login.html')

@app.route('/register')
def register_view():
    return render_template('register.html')

@app.route('/nhanVienTiepNhanUI')
def nhanVienTiepNhanUI_view():
    return render_template('nguoiDung/nhanVienTiepNhanUI.html')

if __name__ == '__main__':
    with app.app_context():
        from N5_QLSuaXeApp import admin
        app.run(debug=True)