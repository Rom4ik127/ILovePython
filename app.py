import os
import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, DecimalField, TextAreaField
from wtforms.validators import DataRequired, Email, Optional, Length

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret')  # для CSRF
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///orders.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --------- Модель базы данных ---------
class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(64), unique=True, nullable=False)
    cargo_type = db.Column(db.String(16), nullable=False)       # 'sand' | 'gravel'
    volume = db.Column(db.Numeric(10, 2), nullable=False)       # куб.м или тонна (по договоренности)
    route_from = db.Column(db.String(255), nullable=False)
    route_to = db.Column(db.String(255), nullable=False)
    transport_type = db.Column(db.String(16), nullable=False)   # 'river' | 'auto'
    contact_name = db.Column(db.String(128), nullable=False)
    contact_phone = db.Column(db.String(64), nullable=False)
    contact_email = db.Column(db.String(255), nullable=True)
    company_name = db.Column(db.String(255), nullable=True)
    company_inn = db.Column(db.String(64), nullable=True)
    company_bik = db.Column(db.String(64), nullable=True)
    comment = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# --------- Форма заявки ---------
class OrderForm(FlaskForm):
    cargo_type = SelectField(
        'Тип груза',
        choices=[('sand', 'Песок'), ('gravel', 'Щебень')],
        validators=[DataRequired()]
    )
    volume = DecimalField('Объем', places=2, validators=[DataRequired()], render_kw={"placeholder": "например, 25.00"})
    route_from = StringField('Откуда', validators=[DataRequired(), Length(max=255)])
    route_to = StringField('Куда', validators=[DataRequired(), Length(max=255)])
    transport_type = SelectField(
        'Транспорт',
        choices=[('river', 'Речной'), ('auto', 'Авто')],
        validators=[DataRequired()]
    )
    contact_name = StringField('Имя контактного лица', validators=[DataRequired(), Length(max=128)])
    contact_phone = StringField('Телефон', validators=[DataRequired(), Length(max=64)])
    contact_email = StringField('Email', validators=[Optional(), Email(), Length(max=255)])
    company_name = StringField('Название компании (для юр. лиц)', validators=[Optional(), Length(max=255)])
    company_inn = StringField('ИНН', validators=[Optional(), Length(max=64)])
    company_bik = StringField('БИК', validators=[Optional(), Length(max=64)])
    comment = TextAreaField('Комментарий', validators=[Optional(), Length(max=2000)])

# --------- Генерация номера заказа ---------
def generate_order_number(cargo_type_code: str) -> str:
    # Префиксы: SAND / GRVL
    prefix = 'SAND' if cargo_type_code == 'sand' else 'GRVL'
    today = datetime.datetime.now().strftime('%Y%m%d')
    # Найдем последний порядковый номер за день
    like_pattern = f"{prefix}-{today}-"
    last = (
        db.session.query(Order)
        .filter(Order.order_number.like(f"{like_pattern}%"))
        .order_by(Order.id.desc())
        .first()
    )
    if last and last.order_number.startswith(like_pattern):
        try:
            seq = int(last.order_number.split('-')[-1]) + 1
        except Exception:
            seq = 1
    else:
        seq = 1
    return f"{prefix}-{today}-{seq:04d}"

# --------- Маршруты ---------
@app.route('/', methods=['GET', 'POST'])
def index():
    form = OrderForm()
    if form.validate_on_submit():
        order_number = generate_order_number(form.cargo_type.data)
        order = Order(
            order_number=order_number,
            cargo_type=form.cargo_type.data,
            volume=form.volume.data,
            route_from=form.route_from.data,
            route_to=form.route_to.data,
            transport_type=form.transport_type.data,
            contact_name=form.contact_name.data,
            contact_phone=form.contact_phone.data,
            contact_email=form.contact_email.data,
            company_name=form.company_name.data,
            company_inn=form.company_inn.data,
            company_bik=form.company_bik.data,
            comment=form.comment.data
        )
        db.session.add(order)
        db.session.commit()
        flash('Заявка отправлена. Мы свяжемся с вами.', 'success')
        return redirect(url_for('order_success', order_number=order_number))
    return render_template('order_form.html', form=form)

@app.route('/success/<order_number>')
def order_success(order_number):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    return render_template('order_success.html', order=order)

@app.route('/orders')
def orders_list():
    # Простая внутренняя страница списка заявок (без аутентификации)
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('orders_list.html', orders=orders)

# --------- Инициализация базы ---------
@app.before_request
def setup_db():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
