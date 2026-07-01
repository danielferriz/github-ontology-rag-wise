from base_logger import logger, wrap_try_catch, config


from sentence_transformers import SentenceTransformer, InputExample, losses, models
from torch.utils.data import DataLoader
import torch
from datasets import Dataset
from tqdm import tqdm
import PyPDF2
import os

import numpy as np
from ttl_reader import extract_ontology_info, find_ttl_files
from typing import List, Union

from tools import list_all_pdf_files

# ------------------
# Step Functions
# ------------------

def get_device():
	if torch.backends.mps.is_available():
		return torch.device("mps")
	elif torch.cuda.is_available():
		return torch.device("cuda")
	else:
		return torch.device("cpu")

def extract_text_from_pdfs():
	pdf_files = list_all_pdf_files(config.bert_input_corpus)
	texts = []
	for pdf_file in tqdm(pdf_files, desc="Extracting text from PDFs"):
		try:
			pdf_reader = PyPDF2.PdfReader(pdf_file)
			text = ''
			for num_page in range(len(pdf_reader.pages)):
				text += pdf_reader.pages[num_page].extract_text() + '\n'
			if text.strip():
				texts.append(text)
		except Exception as e:
			logger.warning(f"Skipping {pdf_file}: {e}")
	return texts


def prepare_sentence_pairs(texts):
	# Very simple heuristic: split paragraphs and pair consecutive ones
	examples = []
	for text in texts:
		paragraphs = [p.strip() for p in text.split('\n') if len(p.strip()) > 0]
		for i in range(len(paragraphs) - 1):
			examples.append(InputExample(texts=[paragraphs[i], paragraphs[i+1]], label=1.0))
	return examples


def fine_tune_sentence_transformer( train_examples, device=None ):
	# Define the SentenceTransformer architecture (CamemBERT + Pooling)
	if device is None:
		device=get_device()
	base_model = config.bert_original_model_name 
	output_dir = config.bert_output_dir
	batch_size = config.bert_training['batch_size']
	epochs = config.bert_training['num_train_epochs']
	word_embedding_model = models.Transformer(base_model)
	pooling_model = models.Pooling(word_embedding_model.get_word_embedding_dimension())
	model = SentenceTransformer(modules=[word_embedding_model, pooling_model], device=str(device))

	# DataLoader
	train_dataloader = DataLoader(train_examples, shuffle=True, batch_size=batch_size)

	# Use cosine similarity loss
	train_loss = losses.CosineSimilarityLoss(model)

	# Train
	model.fit(
		train_objectives=[(train_dataloader, train_loss)],
		epochs=epochs,
		warmup_steps=int(len(train_dataloader) * epochs * 0.1),
		show_progress_bar=True
	)

	# Save fine-tuned model
	model.save(output_dir)
	return model


@wrap_try_catch()
def generate_embeddings(text_input, device=None):
	model_path=config.bert_output_dir
	if device is None:
		device=get_device()
	model = SentenceTransformer(model_path, device=str(device))
	tensor_vector = model.encode([text_input], convert_to_tensor=True, show_progress_bar=False)
	return tensor_vector[0].tolist()