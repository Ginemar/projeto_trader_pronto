import logging

logging.basicConfig(

    filename='logs/operacoes.log',
    level=logging.INFO,
    format='%(asctime)s - %(message)s'

)

def registrar(msg):

    logging.info(msg)