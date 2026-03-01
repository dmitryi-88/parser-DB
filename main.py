from loger import log
import requests
from bs4 import BeautifulSoup
import sqlite3

class DataBaseManager:
    """
    Менеджер контекста для работы с БД.
    """
    def __init__(self, filename):
        self.filename = filename
        self.file =None

    def __enter__(self):
        try:
            self.file = sqlite3.connect(self.filename)
            log.debug(f'Установлено соединение с базой данных - "{self.filename}"')
            return self
        except Exception as e:
            log.error(e)
            raise

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            log.error(f'{exc_type}: {exc_val}')
            self.file.rollback()

        if self.file:
            self.file.commit()
            self.file.close()

        return False

    def sql_execute(self, query, params=None):
        if not params:
            cursor = self.file.cursor().execute(query)
            log.debug(f'Выполнен sql-запрос {query}')
        else:
            cursor = self.file.cursor().execute(query, params)
            log.debug(f'Выполнен sql-запрос {query}, {params}')
        return cursor

    def sql_execute_many(self, query, data):
        cursor = self.file.cursor().executemany(query, data)
        log.debug(f'Выполнен sql-запрос {query}, {data}')
        return cursor


class DataBaseORM:
    """
    ОРМ для работы с БД.
    """

    def __init__(self, db_name):
        self.db_name = db_name

    def create_table(self, table_name, **columns):
        params = ', '.join([f'{key} {value}' for key, value in columns.items()])
        query = f'CREATE TABLE IF NOT EXISTS {table_name} (id INTEGER PRIMARY KEY AUTOINCREMENT, {params})'

        with DataBaseManager(self.db_name) as db:
            db.sql_execute(query)

    def insert(self, table_name, **columns):
        placeholders = ', '.join(['?'] * len(columns.keys()))
        query = (f'INSERT INTO {table_name} ({", ".join([f'{key}' for key in columns.keys()])}) '
                 f'VALUES ({placeholders})')
        values = tuple(columns.values())

        with DataBaseManager(self.db_name) as db:
            db.sql_execute(query, values)

    def insert_many(self, table_name, head: tuple, data):
        if not data:
            log.error('Список данных пустой.')
            raise Exception ('Список данных пустой.')

        placeholders = ', '.join(['?'] * len(head))
        query = f'INSERT INTO {table_name} ({", ".join([line for line in head])}) VALUES ({placeholders})'
        with DataBaseManager(self.db_name) as db:
            db.sql_execute_many(query, data)

    def select(self, table_name, search=None, **params):
        if not search:
            query = f'SELECT * FROM {table_name}'
        else:
            query = f'SELECT {search} FROM {table_name}'

        if params:
            query += ' WHERE ' + ' AND '.join([f'{key} = ?' for key in params.keys()])
            values = tuple(params.values())

            with DataBaseManager(self.db_name) as db:
                result = db.sql_execute(query, values)
                return result.fetchall()
        else:
            with DataBaseManager(self.db_name) as db:
                result = db.sql_execute(query)
                return result.fetchall()

    def update(self, table_name, set_data, **conditions):
        set_keys = ', '.join([f'{key} = ?' for key in set_data.keys()])
        query = f'UPDATE {table_name} SET {set_keys}'

        if conditions:
            query += ' WHERE ' + ' AND '.join([f'{key} = ?' for key in conditions.keys()])

            with DataBaseManager(self.db_name) as db:
                db.sql_execute(query, tuple(list(set_data.values()) + list(conditions.values())))
        else:
            with DataBaseManager(self.db_name) as db:
                db.sql_execute(query, tuple(set_data.values()))

    def delete(self, table_name, **conditions):
        query = f'DELETE FROM {table_name}'
        if conditions:
            query += ' WHERE ' + ' AND '.join([f'{key} = ?' for key in conditions.keys()])
            with DataBaseManager(self.db_name) as db:
                db.sql_execute(query, tuple(conditions.values()))
        else:
            with DataBaseManager(self.db_name) as db:
                db.sql_execute(query)


class Parser:
    """
    Класс для парсинга сайта.
    """
    def __init__(self, url, db_name):
        self.__url = url
        self.headers = {'User-Agent': 'Mozilla/5.0'}
        self.db_name = db_name

    @property
    def url(self):
        return self.__url

    @url.setter
    def url(self, new):
        self.__url = new

    def get_html(self):
        try:
            response = requests.get(
                self.url,
                headers=self.headers,
                timeout=10
            )
            response.raise_for_status()
            return response.text

        except Exception as e:
            log.error(e)
            raise e

    @staticmethod
    def parse(html):
        """
        Парсит сайт, и добавляет данные в БД
        :param html:
        :return:
        """
        soup = BeautifulSoup(html, "html.parser")
        quotes = soup.select('div.linksColumns_columns__k7Dkq')

        data = []

        for div in quotes:
            recipe_name = div.select('a')
            if recipe_name:
                for a in recipe_name:
                    if a:
                        data.append([a.text])

        return data

    def add_to_db(self, data):
        food_db = DataBaseORM(self.db_name)
        food_db.create_table('recipes', food='TEXT NOT NULL')
        food_db.insert_many('recipes', ('food',), data)
        log.debug('Данные загружены в БД.')

    def run(self):
        html = self.get_html()
        data = self.parse(html)
        log.debug('Парсинг завершен.')
        self.add_to_db(data)





recipe_parser = Parser('https://food.ru/encyclopedia/dishes', 'food.db')
recipe_parser.run()

# 414 - 826
# database = DataBaseORM('db_parser.db')
#
# database.create_table('users', name='TEXT NOT NULL', age='INTEGER NOT NULL')
#
# database.insert('users', name='dima', age=10)
# #
# lst = [
#     ('name', 'age'),
#     ('David', 15),
#     ('Alice', 20),
#     ('Bob', 30),
#     ('Charlie', 15)
# ]
# database.insert('users', lst)
#
# print(database.select('users',  id=15))
# print(database.select('users'))
# print(database.select('users', search='name', age=15))
#
# database.update('users', {'name': 'Alexei'}, name='Alice')
# database.update('users', {'name': 'Yulia'}, name='Charlie')
#
# database.delete('users', name='dima')
# database.delete('users', name='Alexei')
